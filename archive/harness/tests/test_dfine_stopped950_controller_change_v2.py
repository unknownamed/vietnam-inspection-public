"""Retained native identity and stdout links; no CPU worker or native queries."""
import ast,importlib.util,json
from copy import deepcopy
from pathlib import Path
import pytest

PROJECT=Path(__file__).resolve().parents[1]


def entry():
    spec=importlib.util.spec_from_file_location('_stopped950_v2_test',PROJECT/'tools/qualify-dfine-stopped950-controller-change-v2.py')
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def facts(m):
    launch=deepcopy(m.STUB)
    stage={'owner_sid':m.ACTUAL_PARENT['owner_sid'],'process_created_filetime':134366361115264520,
        'parent_guard':{'header':{'parent':deepcopy(m.ACTUAL_PARENT)}}}
    return launch,stage


def test_retained_stub_and_actual_controller_can_be_distinct():
    m=entry();launch,stage=facts(m)
    assert m.actual_native_controller(launch,stage) is None
    assert launch['pid']!=stage['parent_guard']['header']['parent']['pid']


@pytest.mark.parametrize('damage',['native_PID','native_start','SID','stub_PID','stub_start','child_time','boolean_time'])
def test_other_native_or_launcher_identity_fails_closed(damage):
    m=entry();launch,stage=facts(m);parent=stage['parent_guard']['header']['parent']
    if damage=='native_PID':parent['pid']+=1
    elif damage=='native_start':parent['process_created_filetime']+=1
    elif damage=='SID':stage['owner_sid']='S-1-fixture-other'
    elif damage=='stub_PID':launch['pid']=m.ACTUAL_PARENT['pid']
    elif damage=='stub_start':launch['process_created_filetime']+=1
    elif damage=='child_time':stage['process_created_filetime']=m.ACTUAL_PARENT['process_created_filetime']-1
    else:launch['process_created_filetime']=True
    with pytest.raises(ValueError):m.actual_native_controller(launch,stage)


def test_core_qualify_and_all_other_functions_keep_original_code():
    m=entry();core=m.core_module();original=m.c.load(PROJECT/m.CORE[0],m.CORE[1],'_original_55546_for_AST_compare')
    for name in ('qualify','controller_delta','original_module','read'):
        left,right=getattr(core,name).__code__,getattr(original,name).__code__
        assert left.co_code==right.co_code and left.co_consts==right.co_consts and left.co_names==right.co_names
    assert 'actual_native_controller' in core.source_authority.__code__.co_names
    assert 'CPU_stage_must_belong_to_exact_launched_controller' not in core.source_authority.__code__.co_consts


def test_actual_stdout_chains_failed_outer_to_success_CPU_without_claiming_outer_cleanup():
    m=entry();core=m.core_module();value=m.stdout_chain(core)
    assert value['stdout_is_not_direct_CPU_success_or_cleanup_receipt'] is True
    assert value['outer_report']['sha256']=='57dff60337329031274ee2419b1e3577b2b690c202ab4150730956e6a4f6fb1e'
    assert value['actual_CPU_report']['sha256']=='e5f5ec77301a8cbe96b534032cc7a03b9b9d1a81a6aaeb4426e0757b555409dc'


def test_default_never_runs_metadata_or_writes(tmp_path,monkeypatch):
    m=entry();monkeypatch.setattr(m,'PROJECT',tmp_path);monkeypatch.setattr(m,'qualify',lambda:pytest.fail('closed default'))
    assert m.main([])==0 and list(tmp_path.iterdir())==[]
