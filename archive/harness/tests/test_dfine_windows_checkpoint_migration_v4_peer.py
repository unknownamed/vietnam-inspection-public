"""Fake clocks/native readbacks only; no model, actual handles or processes."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from mnc_harness import dfine_windows_parent_guard as guard

PROJECT=Path(__file__).resolve().parents[1]


@pytest.fixture
def profile(tmp_path):
    cwd=tmp_path/str(uuid4());cwd.mkdir();sid='S-1-5-21-1015'
    parent={'pid':101,'owner_sid':sid,'process_created_filetime':201}
    owner={'pid':102,'owner_sid':sid,'process_created_filetime':202,'job_id':cwd.name}
    header=guard.make_header(job_id=cwd.name,cwd=cwd,owner=owner,parent_identity=parent,
        parent_source_sha256='a'*64,registration_sha256='b'*64,controls={'cpu_affinity_mask':15})
    controls={'job_limit_flags':0x2000|0x100|0x200,'process_memory_max_bytes':guard.MEMORY,'job_memory_max_bytes':guard.MEMORY,
        'members':[{k:owner[k] for k in ('pid','owner_sid','process_created_filetime')}|
            {'cpu_affinity_mask':15,'priority_class_value':0x4000}]}
    def heartbeat(sequence=1,now=0.):
        return {'schema_version':1,'purpose':guard.PURPOSE,'header':deepcopy(header),'sequence':sequence,'sampled_monotonic':now,
            'sample_duration_seconds':.01,'observed_max_gap_seconds':.1,'native_controls':deepcopy(controls),
            'host':{'available_ram_bytes':8*1024**3,'disk_free_bytes':32*1024**3,'observed_monotonic':now}}
    return SimpleNamespace(cwd=cwd,owner=owner,header=header,controls=controls,heartbeat=heartbeat)


@pytest.mark.parametrize('change',['stale','future','out_of_order','source','parent_pid','child_start','member_pid',
    'unknown_memory','priority','host_unknown','bool_sequence','actual_gap','read_duration'])
def test_heartbeat_rejects_stale_reordered_unbound_or_unknown_native_facts(profile,change):
    p=profile;v=p.heartbeat(sequence=2,now=10.);now=10.;previous=1
    if change=='stale':now=15.01
    elif change=='future':now=9.99
    elif change=='out_of_order':previous=3
    elif change=='source':v['header']['parent_source_sha256']='c'*64
    elif change=='parent_pid':v['header']['parent']['pid']=333
    elif change=='child_start':v['native_controls']['members'][0]['process_created_filetime']+=1
    elif change=='member_pid':v['native_controls']['members'][0]['pid']=999
    elif change=='unknown_memory':v['native_controls']['job_memory_max_bytes']=None
    elif change=='priority':v['native_controls']['members'][0]['priority_class_value']=0x20
    elif change=='host_unknown':v['host']['available_ram_bytes']=None
    elif change=='bool_sequence':v['sequence']=True
    elif change=='actual_gap':v['observed_max_gap_seconds']=5.01
    else:v['sample_duration_seconds']=5.01
    with pytest.raises(ValueError):guard.validate_heartbeat(v,p.header,now=now,previous_sequence=previous)


def test_same_fresh_sequence_can_be_read_at_multiple_child_io_boundaries(profile):
    v=profile.heartbeat(sequence=3,now=4.)
    assert guard.validate_heartbeat(v,profile.header,now=4.2,previous_sequence=3)==3
    assert guard.validate_heartbeat(v,profile.header,now=4.3,previous_sequence=3)==3


def sampler(profile,monkeypatch):
    p=profile;clock=SimpleNamespace(now=0.);published=[]
    def publish(path,value):
        published.append(deepcopy(value));path.write_text(json.dumps(value),encoding='utf8')
    runtime=SimpleNamespace(host_resources=lambda cwd:{'available_ram_bytes':8*1024**3,'disk_free_bytes':32*1024**3,
        'observed_monotonic':clock.now},check_host=lambda value:None)
    ident={k:p.owner[k] for k in ('pid','owner_sid','process_created_filetime')}
    member=SimpleNamespace(**ident,value=lambda:ident.copy())
    members=SimpleNamespace(observe_job_members=lambda child:(member,))
    monkeypatch.setattr(guard,'native_controls',lambda *args:deepcopy(p.controls))
    value=guard.ParentSampler(object(),runtime,members,p.header,p.cwd,publish,clock=lambda:clock.now)
    return value,clock,published


def test_blocked_read_six_seconds_is_allowed_only_with_fresh_real_parent_samples(profile,monkeypatch):
    p=profile;parent,clock,published=sampler(p,monkeypatch)
    path=PROJECT/'tools/migrate-dfine-windows-checkpoint-v4.py'
    spec=importlib.util.spec_from_file_location('_peer_v4_blocked_read_monitor',path)
    worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
    monkeypatch.setattr(worker,'time',SimpleNamespace(monotonic=lambda:clock.now))
    snapshot_reader=guard.read_heartbeat_snapshot
    monkeypatch.setattr(guard,'read_heartbeat_snapshot',lambda path,header:snapshot_reader(path,header,
        opener=lambda p:p.open('rb',buffering=0),fd_sid_reader=lambda stream:p.owner['owner_sid']))
    native={'explicit_direct_native_readback':True}
    runtime=SimpleNamespace(native_environment=lambda *a,**k:native,check_host=lambda _:None,host_resources=lambda _: {})
    contract=SimpleNamespace(require=guard.require,parse=json.loads,bounded_raw=lambda path,limit:Path(path).read_bytes())
    child=worker.Monitor(runtime,p.owner,p.cwd,contract=contract,parent_guard=guard,header=p.header)
    parent.sample();child.sample()
    # The child is blocked in I/O for six seconds. The parent independently
    # samples at2/4/6 seconds; no stale timestamp is reset by the child.
    for now in (2.,4.,6.):clock.now=now;parent.sample()
    child.sample();parent.assert_fresh(final=True)
    assert child.evidence()['observed_sequence']==4 and child.evidence()['direct_native_checks']==2
    assert child.evidence()['inter_io_elapsed_is_resource_gap'] is False
    assert parent.evidence()['observed_max_gap_seconds']==2. and parent.evidence()['final_freshness_checked'] is True
    assert [v['sequence'] for v in published]==[1,2,3,4]


def test_actual_parent_gap_cannot_be_repaired_by_a_new_sample(profile,monkeypatch):
    parent,clock,published=sampler(profile,monkeypatch);parent.sample();clock.now=5.01
    with pytest.raises(ValueError,match='actual_sampler_gap'):parent.sample()
    assert len(published)==1 and parent.evidence()['checks']==1


def test_final_poll_freshness_remains_required_after_child_exit(profile,monkeypatch):
    parent,clock,_=sampler(profile,monkeypatch);parent.sample();clock.now=5.01
    with pytest.raises(ValueError,match='stale_or_gap'):parent.assert_fresh(final=True)
    assert parent.evidence()['final_freshness_checked'] is False


def test_heartbeat_retained_atomic_version_fd_is_valid_when_path_has_newer_version(profile):
    p=profile;path=p.cwd/'parent-control-heartbeat.json';old=json.dumps(p.heartbeat(1,0.)).encode()
    newer=json.dumps(p.heartbeat(2,1.)).encode();path.write_bytes(old)
    def replacing_opener(selected):
        # Explicit Windows-friendly replacement fixture: retain the old actual
        # inode, atomically publish the new path, return the old-version FD.
        retained=selected.with_name('retained-old-version');selected.rename(retained)
        temporary=selected.with_name('new-version');temporary.write_bytes(newer);temporary.replace(selected)
        return retained.open('rb',buffering=0)
    raw=guard.read_heartbeat_snapshot(path,p.header,opener=replacing_opener,fd_sid_reader=lambda stream:p.owner['owner_sid'])
    assert raw==old and path.read_bytes()==newer
    assert guard.validate_heartbeat(json.loads(raw),p.header,now=1.,previous_sequence=1)==1


def test_heartbeat_fd_mutation_is_rejected_even_with_matching_owner(profile):
    p=profile;path=p.cwd/'parent-control-heartbeat.json';path.write_text(json.dumps(p.heartbeat()),encoding='utf8')
    class MutatingReader:
        def __init__(self):self.stream=path.open('r+b',buffering=0)
        def __enter__(self):return self
        def __exit__(self,*args):self.stream.close()
        def fileno(self):return self.stream.fileno()
        def read(self,size):
            raw=self.stream.read(size);self.stream.seek(0,2);self.stream.write(b' ');return raw
    with pytest.raises(ValueError,match='heartbeat_fd_changed'):
        guard.read_heartbeat_snapshot(path,p.header,opener=lambda selected:MutatingReader(),fd_sid_reader=lambda stream:p.owner['owner_sid'])


def test_heartbeat_fd_owner_cannot_be_replaced_by_path_owner_claim(profile):
    p=profile;path=p.cwd/'parent-control-heartbeat.json';path.write_text(json.dumps(p.heartbeat()),encoding='utf8')
    with pytest.raises(ValueError,match='heartbeat_fd_owner_changed'):
        guard.read_heartbeat_snapshot(path,p.header,opener=lambda selected:selected.open('rb',buffering=0),fd_sid_reader=lambda stream:'S-1-5-21-9999')


@pytest.mark.parametrize('links,replace_path,accepted',[( [1,0],True,True),([0,0],True,True),([1,0],False,False),([0,0],False,False),([1,2],True,False)])
def test_only_positively_replaced_heartbeat_generation_can_retire_its_fd_link(profile,monkeypatch,links,replace_path,accepted):
    p=profile;path=p.cwd/'parent-control-heartbeat.json';old=json.dumps(p.heartbeat(1,0.)).encode();path.write_bytes(old)
    original_fstat=guard.os.fstat;calls=[]
    def fstat(fd):
        value=original_fstat(fd);index=min(len(calls),1);calls.append(True)
        return SimpleNamespace(st_dev=value.st_dev,st_ino=value.st_ino,st_size=value.st_size,st_mtime_ns=value.st_mtime_ns,
            st_mode=value.st_mode,st_nlink=links[index],st_file_attributes=getattr(value,'st_file_attributes',0))
    def opener(selected):
        if not replace_path:return selected.open('rb',buffering=0)
        retained=selected.with_name('retired-version');selected.rename(retained)
        fresh=selected.with_name('fresh-version');fresh.write_text(json.dumps(p.heartbeat(2,1.)),encoding='utf8');fresh.replace(selected)
        return retained.open('rb',buffering=0)
    monkeypatch.setattr(guard.os,'fstat',fstat)
    action=lambda:guard.read_heartbeat_snapshot(path,p.header,opener=opener,fd_sid_reader=lambda stream:p.owner['owner_sid'])
    if accepted:assert action()==old
    else:
        with pytest.raises(ValueError):action()
