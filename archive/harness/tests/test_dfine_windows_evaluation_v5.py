"""New V13 handoff/wait gates only; source-only, no native, photos or ML."""
import ast,json,runpy
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import pytest

PROJECT=Path(__file__).resolve().parents[1]
ENTRY='tools/run-dfine-windows-dev-v5.py'


def module(path):return runpy.run_path(str(PROJECT/path),run_name='_DEV5_retarget_test')


def test_retarget_and_all_prediction_scoring_bodies_preserve_completed_baseline():
    new=module('mnc_harness/dfine_windows_evaluation_v5.py');old=module('mnc_harness/dfine_windows_evaluation_v4.py')
    assert new['DEPENDENCIES']=={**old['DEPENDENCIES'],
        'train_parent':'tools/run-dfine-windows-training-v13.py',
        'train_contract':'mnc_harness/dfine_windows_training_contract_v13.py',
        'parent_guard':'profiles/dfine-windows-training-v13/mnc_harness/dfine_windows_parent_guard.py'}
    assert new['LIMITS']==old['LIMITS']
    for name in ('SCORER_SHA','SCORING_SOURCES','POLICY_SHA','CLEAN_SHA','DATASET_SHA','GEOMETRY_SHA','PRECISION'):
        assert new[name]==old[name]
    for name in ('completed_training','score_complete','diagnostic_projection','_frozen_score_complete'):
        assert new[name].__code__.co_code==old[name].__code__.co_code
        assert new[name].__code__.co_consts==old[name].__code__.co_consts
    w=module('mnc_harness/adapters/dfine_windows_prediction_worker_v5.py')['build_worker']()
    prior=module('mnc_harness/adapters/dfine_windows_prediction_worker_v4.py')['build_worker']()
    for name in ('run','install_prediction_io'):
        assert w[name].__code__.co_code==prior[name].__code__.co_code
    assert 'mnc_harness/dfine_windows_evaluation_v5.py' in w['run'].__code__.co_consts


def test_default_closed_and_actual_V13_API_adapted_without_prepare():
    p=module(ENTRY);assert p['REGISTRATION_SHA'] is None and p['main']([])==0
    with pytest.raises(ValueError,match='registration_pending'):p['prepare']()
    train=SimpleNamespace(**module('tools/run-dfine-windows-training-v13.py'))
    api=p['_parent']['training_api'](train)
    assert api.prepare is train.prepare and api.validate_success is train._parent['validate_success']
    assert api.backend_access is train._parent['backend_access']


def fixture_metadata(p,tmp_path,monkeypatch):
    scope=p['completion_observation'].__globals__;monkeypatch.setitem(scope,'PROJECT',tmp_path)
    owner=module('mnc_harness/dfine_backend_owner.py')
    value={'schema_version':1,'purpose':owner['PURPOSE'],'training_run_id':p['TRAIN_RUN'],
        'identity_sha256':p['TRAIN_IDENTITY'],'revision':1,'previous_sha256':'a'*64,'selected_backend':'windows_cuda',
        'active':{'attempt_id':'00000000-0000-4000-8000-5049b482c9cf','backend':'windows_cuda',
            'parent_source_sha256':p['TRAIN_PARENT_SHA'],'registration_sha256':p['TRAIN_REGISTRATION_SHA']},
        'latest':{'source_report':{'path':'qa-output/explicit-fixture.json','sha256':'b'*64},
            'payload_sha256':'c'*64,'updates':1450,'committed_exposures':22970,'cursor':{'epoch':23,'index':16},
            'scope':owner['SCOPE']}}
    state={'state':'active','training_run_id':p['TRAIN_RUN'],'identity_sha256':p['TRAIN_IDENTITY'],
        'active_job_id':'explicit_fixture','active_stage_job_id':'explicit_fixture','active_stage_role':'train_gpu'}
    state_path=tmp_path/'runtime/dfine-windows-training-v13/run.json';state_path.parent.mkdir(parents=True)
    owner_path=tmp_path/owner['RELATIVE']
    def write():
        state_path.write_text(json.dumps(state),encoding='utf-8');owner_path.write_text(json.dumps(value),encoding='utf-8')
    monkeypatch.setattr(p['c'],'load',lambda *a:SimpleNamespace(**owner))
    write();return state,value,write


def test_wait_observation_does_not_prepare_register_or_execute(monkeypatch,tmp_path):
    p=module(ENTRY);fixture_metadata(p,tmp_path,monkeypatch)
    monkeypatch.setitem(p['_parent'],'prepare',lambda:pytest.fail('no waiting preparation'))
    monkeypatch.setitem(p['_parent'],'execute',lambda:pytest.fail('no waiting execution'))
    assert p['completion_observation']()=='waiting'
    assert not (tmp_path/'configs').exists()


@pytest.mark.parametrize('changed',['blocked','unknown','run','backend','source','registration'])
def test_wait_exits_on_failed_unknown_or_changed_owner(monkeypatch,tmp_path,changed):
    p=module(ENTRY);state,owner,write=fixture_metadata(p,tmp_path,monkeypatch)
    if changed in ('blocked','unknown'):state['state']=changed
    elif changed=='run':state['training_run_id']='unknown'
    elif changed=='backend':owner['selected_backend']=owner['active']['backend']='lab_cuda'
    elif changed=='source':owner['active']['parent_source_sha256']='d'*64
    elif changed=='registration':owner['active']['registration_sha256']='e'*64
    write()
    with pytest.raises(ValueError):p['completion_observation']()


def test_final_ledger_does_not_outrun_global_owner_cleanup_publication(monkeypatch,tmp_path):
    p=module(ENTRY);state,owner,write=fixture_metadata(p,tmp_path,monkeypatch)
    state.update(state='completed',active_job_id=None,active_stage_job_id=None,active_stage_role=None);write()
    assert p['completion_observation']()=='waiting'
    owner['active']=None;write()
    with pytest.raises(ValueError,match='final_tip_changed'):p['completion_observation']()
    owner['latest'].update(updates=2520,committed_exposures=39920,cursor={'epoch':40,'index':0});write()
    assert p['completion_observation']()=='completed'


@pytest.mark.parametrize('changed',['owner_run','owner_identity'])
def test_explicit_wait_owner_identity_binding(monkeypatch,tmp_path,changed):
    p=module(ENTRY);state,owner,write=fixture_metadata(p,tmp_path,monkeypatch)
    owner['training_run_id' if changed=='owner_run' else 'identity_sha256']='unknown';write()
    # Exercise the waiter's explicit constants independently of the existing
    # frozen owner validator, which also rejects both mismatches.
    monkeypatch.setattr(p['c'],'load',lambda *a:SimpleNamespace(
        RELATIVE='runtime/dfine-backend-owner-v1.json',validate=lambda value:value))
    with pytest.raises(ValueError,match='global_run_or_identity_changed'):p['completion_observation']()


def test_interrupted_actual_admission_does_not_claim_DEV_never_started(monkeypatch,capsys):
    p=module(ENTRY)
    def interrupted(args):raise KeyboardInterrupt
    monkeypatch.setitem(p['_parent'],'main',interrupted)
    assert p['main'](['--execute','--from-completed-train'])==2
    result=json.loads(capsys.readouterr().out)
    assert result['actual_admission_entered'] is True and result['DEV_started'] is None


def test_wait_loop_triggers_original_real_admission_without_new_scheduler(monkeypatch):
    p=module(ENTRY);scope=p['main'].__globals__;events=[];observations=iter(['waiting','waiting','completed'])
    monkeypatch.setitem(scope,'completion_observation',lambda:next(observations))
    monkeypatch.setattr(scope['time'],'sleep',lambda seconds:events.append(('metadata_wait',seconds)))
    monkeypatch.setitem(p['_parent'],'main',lambda args:events.append(('actual_frozen_admission',args)) or 0)
    assert p['main'](['--execute','--from-completed-train','--wait-for-training'])==0
    assert events==[('metadata_wait',30),('metadata_wait',30),
        ('actual_frozen_admission',['--execute','--from-completed-train'])]


def test_existing_execute_adds_one_owner_gate_only_inside_original_two_locks():
    p=module(ENTRY);prior=module('tools/run-dfine-windows-dev-v4.py')
    for name in ('protected_stage','completed_train_registration'):
        assert p[name].__code__.co_code==prior[name].__code__.co_code
    # The compiled original execute retains its two locks and original body;
    # the one injected callable must precede any root/QA/output creation.
    import dis
    instructions=list(dis.get_instructions(p['execute']))
    gate=next(i for i,v in enumerate(instructions) if v.argval=='global_final_owner')
    assert sum(v.argval=='global_final_owner' for v in instructions)==1
    assert sum(v.opname=='BEFORE_WITH' for v in instructions[:gate])==2
    assert next(i for i,v in enumerate(instructions) if v.argval=='mkdir')>gate


def test_global_final_owner_demands_exact_proof_bound_report_payload_and_progress(tmp_path):
    p=module(ENTRY);calls=[]
    c=p['c'];checkpoint={'sha256':'a'*64,'updates':2520,'committed_exposures':39920,'cursor':{'epoch':40,'index':0}}
    pin={'path':'qa-output/dfine-windows-training-v13/explicit-fixture.json','sha256':'b'*64}
    returned={'active':None,'latest':{'source_report':{'path':str(PROJECT/pin['path']),'sha256':pin['sha256']}}}
    def require_latest(root,**kwargs):calls.append((root,kwargs));return returned,'c'*64
    context={'train':SimpleNamespace(c=c,backend_access=lambda base:{'expected_sid':'explicit-owner','sid_reader':'explicit-reader'}),
        'base':{'backend_owner':SimpleNamespace(require_latest=require_latest)},'checkpoint':checkpoint,
        'registration':{'training_report':pin}}
    p['global_final_owner'](context)
    assert calls==[(PROJECT,{'expected_source_report_sha256':'b'*64,'expected_payload_sha256':'a'*64,
        'progress':{k:checkpoint[k] for k in ('updates','committed_exposures','cursor')},
        'requested_backend':'windows_cuda','expected_sid':'explicit-owner','sid_reader':'explicit-reader'})]
    returned['active']={'explicit':'other-owner'}
    with pytest.raises(ValueError):p['global_final_owner'](context)
    returned['active']=None;returned['latest']['source_report']['path']=str(tmp_path/'wrong.json')
    with pytest.raises(ValueError):p['global_final_owner'](context)
