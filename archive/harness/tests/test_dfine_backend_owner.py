"""Temporary files and fake SID reader; no native/actual registry access."""
from copy import deepcopy
from uuid import uuid4
import pytest
from mnc_harness import dfine_backend_owner as b

SID='S-1-5-21-explicit-fixture'


@pytest.fixture
def registry(tmp_path):
    value={'schema_version':1,'purpose':b.PURPOSE,'training_run_id':b.RUN,'identity_sha256':b.IDENTITY,
        'revision':0,'previous_sha256':None,'selected_backend':None,'active':None,'latest':{
        'source_report':{'path':'qa-output/actual-cpu650.json','sha256':'9'*64},'payload_sha256':'4'*64,
        'updates':650,'committed_exposures':10300,'cursor':{'epoch':10,'index':320},'scope':b.SCOPE}}
    path=tmp_path/b.RELATIVE;path.parent.mkdir();path.write_bytes(b.canonical(value))
    return tmp_path,value,{'expected_sid':SID,'sid_reader':lambda _:SID}


def check(root,kw,*,backend='windows_cuda',update=650):
    return b.require_latest(root,expected_source_report_sha256='9'*64,expected_payload_sha256='4'*64,
        progress={'updates':update,'committed_exposures':10300,'cursor':{'epoch':10,'index':320}},requested_backend=backend,**kw)


def test_initial650_is_not_performance_proof_and_no_initializer(registry):
    root,value,kw=registry
    got,pin=check(root,kw)
    assert got==value and b.sha(pin) and got['latest']['scope']==b.SCOPE
    assert not hasattr(b,'initialize')


def test_reserve_cleanup_unknown_hold_and_qualified700_makes650_stale(registry):
    root,value,kw=registry;_,pin=check(root,kw)
    reserved=deepcopy(value);reserved.update(revision=1,previous_sha256=pin,selected_backend='windows_cuda',
        active={'backend':'windows_cuda','attempt_id':str(uuid4()),'parent_source_sha256':'a'*64,'registration_sha256':'b'*64})
    actual,pin=b.compare_exchange(root,pin,reserved,locks_held=True,**kw)
    with pytest.raises(ValueError,match='unknown_owner_holds'):check(root,kw)
    finished=deepcopy(actual);finished.update(revision=2,previous_sha256=pin,active=None)
    finished['latest']={'source_report':{'path':'qa-output/actual700.json','sha256':'7'*64},'payload_sha256':'6'*64,
        'updates':700,'committed_exposures':11090,'cursor':{'epoch':11,'index':112},'scope':b.SCOPE}
    with pytest.raises(ValueError,match='cannot_be_cleared'):b.compare_exchange(root,pin,finished,locks_held=True,**kw)
    b.compare_exchange(root,pin,finished,locks_held=True,cleanup_verified=True,**kw)
    with pytest.raises(ValueError,match='stale_training_tip'):check(root,kw)


@pytest.mark.parametrize('change',['active','backend','payload','sid','progress','alias','link','missing'])
def test_wrong_owner_or_stale650_or_missing_record_never_admits(registry,change,monkeypatch):
    root,value,kw=registry;path=root/b.RELATIVE
    if change=='active':
        value['selected_backend']='lab_cuda';value['active']={'backend':'lab_cuda','attempt_id':str(uuid4()),'parent_source_sha256':'a'*64,'registration_sha256':'b'*64}
    elif change=='backend':value['selected_backend']='lab_cuda'
    elif change=='payload':value['latest']['payload_sha256']='f'*64
    elif change=='progress':value['latest']['committed_exposures']=10301
    elif change=='sid':kw['sid_reader']=lambda _:'S-1-other'
    elif change=='alias':
        from pathlib import Path
        from types import SimpleNamespace
        import stat
        original=Path.lstat
        def aliased(node,*args,**kwargs):
            return SimpleNamespace(st_mode=stat.S_IFLNK,st_file_attributes=0) if node==path else original(node,*args,**kwargs)
        monkeypatch.setattr(Path,'lstat',aliased)
    elif change=='link':
        import os;os.link(path,path.with_name('second-link'))
    else:path.unlink()
    if change not in ('alias','link','missing'):path.write_bytes(b.canonical(value))
    with pytest.raises((ValueError,OSError)):check(root,kw)


def test_cas_unchanged_tip_for_migration_and_original_two_locks_required(registry):
    root,value,kw=registry;_,pin=check(root,kw)
    changed=deepcopy(value);changed.update(revision=1,previous_sha256=pin,selected_backend='lab_cuda')
    with pytest.raises(ValueError,match='two_locks'):b.compare_exchange(root,pin,changed,locks_held=False,**kw)
    changed['latest']['payload_sha256']='f'*64
    with pytest.raises(ValueError,match='cannot_relabel'):b.compare_exchange(root,pin,changed,locks_held=True,**kw)


def test_concurrent_cas_or_changed_raw_does_not_overwrite(registry):
    root,value,kw=registry;_,pin=check(root,kw);changed=deepcopy(value)
    changed.update(revision=1,previous_sha256=pin,selected_backend='windows_cuda')
    with pytest.raises(ValueError,match='compare_exchange'):b.compare_exchange(root,'f'*64,changed,locks_held=True,**kw)
    assert check(root,kw)[1]==pin


def test_active_owner_cannot_be_replaced_even_with_cleanup_declaration(registry):
    root,value,kw=registry;_,pin=check(root,kw)
    value.update(revision=1,previous_sha256=pin,selected_backend='windows_cuda',active={
        'backend':'windows_cuda','attempt_id':str(uuid4()),'parent_source_sha256':'a'*64,'registration_sha256':'b'*64})
    value,pin=b.compare_exchange(root,pin,value,locks_held=True,**kw)
    changed=deepcopy(value);changed.update(revision=2,previous_sha256=pin)
    changed['active']['attempt_id']=str(uuid4())
    with pytest.raises(ValueError,match='cannot_be_replaced'):
        b.compare_exchange(root,pin,changed,locks_held=True,cleanup_verified=True,**kw)


def test_tip_cannot_advance_without_fully_verified_cleanup(registry):
    root,value,kw=registry;_,pin=check(root,kw)
    value.update(revision=1,previous_sha256=pin)
    value['latest'].update(updates=700,committed_exposures=11090,cursor={'epoch':11,'index':112})
    with pytest.raises(ValueError,match='advance_requires_cleanup'):
        b.compare_exchange(root,pin,value,locks_held=True,cleanup_verified=False,**kw)
