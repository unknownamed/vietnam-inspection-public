"""Synthetic proc dictionary only; no native child/thread/process/SSH."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from mnc_harness import lab_terminal_diagnostics as d


def fixture(*,state='S',uid=1015,cwd_missing=False,proc_gone=False):
    pid=577;root=Path('/fixture/proc')/str(pid);cg='/fixture/unit.service';files={}
    fields=[state,'501','577']+['0']*16+['4001']
    files[root/'stat']=('577 (owned name) '+' '.join(fields)).encode();files[root/'cgroup']=('0::'+cg).encode()
    files[Path('/fixture/cg')/cg.lstrip('/')/'cgroup.procs']=b'501\n577\n'
    reads=[]
    def read(path,limit):reads.append(str(path));return files[path]
    def lstat(path):
        if proc_gone:raise FileNotFoundError()
        return SimpleNamespace(st_uid=uid)
    def link(path):
        reads.append('cwd')
        if cwd_missing:raise FileNotFoundError()
        return '/private/own'
    options=dict(own_uid=1015,cgroup=cg,expected_key=(577,1015,4001),proc_root=Path('/fixture/proc'),cgroup_root=Path('/fixture/cg'),
        read_bytes=read,lstat=lstat,readlink=link,clock=lambda:10.,recorded_main={'pid':577,'uid':1015,'start_ticks':4001,'pgid':577,'parent_pid':501,'returncode':None})
    return options,files,reads


def test_live_non_z_missing_cwd_is_recorded_not_retired_or_waited():
    options,files,reads=fixture(state='S',cwd_missing=True);value=d.terminal_snapshot(577,**options)
    assert value['observed_key']==[577,1015,4001] and value['proc_state']=='S' and value['parent_pid']==501
    assert value['cwd_readable'] is False and value['same_owned_cgroup'] is True and value['fresh_cgroup_contains_pid'] is True
    assert value['same_recorded_main_key'] is True and value['recorded_main_returncode'] is None
    assert value['accepted_as_retired'] is value['qualification_authority'] is value['wait_or_poll_called'] is value['signals_sent'] is False


@pytest.mark.parametrize('state',['Z','X','R','D'])
def test_actual_state_is_retained_without_interpreting_it_as_cleanup(state):
    options,files,reads=fixture(state=state);value=d.terminal_snapshot(577,**options)
    assert value['proc_state']==state and value['same_expected_key'] is True and value['accepted_as_retired'] is False


def test_other_candidate_is_not_inferred_to_be_recorded_main():
    options,files,reads=fixture();options['recorded_main']['pid']=123
    value=d.terminal_snapshot(577,**options)
    assert value['same_recorded_main_key'] is False and value['recorded_main_pid']==123


def test_missing_proc_remains_absent_unknown_key_even_if_cgroup_lists_it():
    options,files,reads=fixture(proc_gone=True);value=d.terminal_snapshot(577,**options)
    assert value['proc_present_before'] is value['proc_present_after'] is False
    assert value['observed_key'] is value['proc_state'] is value['same_expected_key'] is None
    assert value['fresh_cgroup_contains_pid'] is True and value['accepted_as_retired'] is False


def test_permission_error_has_sanitized_type_errno_without_fabricated_absence():
    options,files,reads=fixture()
    def denied(path):raise PermissionError(13,'DO NOT RETAIN THIS RAW MESSAGE')
    options['lstat']=denied;value=d.terminal_snapshot(577,**options)
    assert value['proc_present_before'] is value['proc_present_after'] is None
    assert value['read_errors']['proc_directory_before']=={'exception_type':'PermissionError','errno':13,'winerror':None}
    assert 'DO NOT' not in str(value) and value['observed_key'] is None


def test_foreign_uid_never_reads_cwd_or_cgroup_details():
    options,files,reads=fixture(uid=1008);value=d.terminal_snapshot(577,**options)
    assert value['own_uid_observed'] is False and value['same_expected_key'] is False
    assert 'cwd' not in reads and not any(v.endswith('/577/cgroup') for v in reads)
    assert value['same_owned_cgroup'] is None and value['accepted_as_retired'] is False
