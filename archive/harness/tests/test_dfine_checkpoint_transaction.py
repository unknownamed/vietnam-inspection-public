"""Real local byte/FD transaction tests with fake serializers; never import ML."""
import ast
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import stat
from types import SimpleNamespace

import pytest

from mnc_harness.adapters import dfine_worker_v5 as worker

STAGES=('before_generation','after_payload_fsync','after_payload_hash','after_receipt_fsync',
    'after_commit_fsync','before_pointer_replace','after_pointer_replace','after_pointer_directory_fsync')


@pytest.fixture
def store(tmp_path,monkeypatch):
    lstat,fstat=Path.lstat,os.fstat
    def facts(value):
        row=SimpleNamespace(**{k:getattr(value,k) for k in ('st_dev','st_ino','st_uid','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')})
        row.st_uid=1015;row.st_mode=stat.S_IFMT(value.st_mode)|(0o700 if stat.S_ISDIR(value.st_mode) else 0o600)
        # Windows lazy timestamps differ at handle close. Production Linux
        # retains exact nanosecond values; only this fixture normalizes Windows.
        if os.name=='nt':row.st_mtime_ns=row.st_ctime_ns=0
        return row
    monkeypatch.setattr(Path,'lstat',lambda path:facts(lstat(path)))
    monkeypatch.setattr(os,'fstat',lambda fd:facts(fstat(fd)))
    monkeypatch.setattr(os,'getuid',lambda:1015,raising=False)
    monkeypatch.setattr(os,'O_NOFOLLOW',getattr(os,'O_NOFOLLOW',0),raising=False)
    monkeypatch.setattr(os,'O_NONBLOCK',getattr(os,'O_NONBLOCK',0),raising=False)
    monkeypatch.setattr(os,'posix_fadvise',lambda *a:None,raising=False)
    monkeypatch.setattr(os,'POSIX_FADV_SEQUENTIAL',2,raising=False)
    monkeypatch.setattr(os,'POSIX_FADV_DONTNEED',4,raising=False)
    monkeypatch.setattr(worker.time,'sleep',lambda _:None)
    syncs=[];monkeypatch.setattr(worker,'_checkpoint_sync_directory',lambda path:syncs.append(Path(path)))
    return SimpleNamespace(folder=tmp_path,binding={'explicit_fixture':True},settings=worker.TrainSettings(),syncs=syncs)


def publish(s,epoch=0,index=800,*,metadata=None):
    updates=epoch*63+index//16;exposures=epoch*998+index
    return worker.publish_training_checkpoint(s.folder,lambda stream:stream.write(('synthetic-payload-'+str(updates)).encode()),
        binding=s.binding,settings_sha256=s.settings.fingerprint,cursor={'epoch':epoch,'index':index},updates=updates,exposures=exposures,
        migration_attestation_sha256=metadata)


def resolve(s):return worker.resolve_training_checkpoint(s.folder/'latest.checkpoint.json',expected_binding=s.binding,expected_settings_sha256=s.settings.fingerprint)


@pytest.mark.parametrize('stage',STAGES)
@pytest.mark.parametrize('previous',[True,False])
def test_interrupt_at_every_publication_stage_never_selects_partial_generation(store,monkeypatch,stage,previous):
    old=publish(store) if previous else None
    old_bytes={path:Path(path).read_bytes() for path in (old['path'],old['receipt_path'])} if old else {}
    def fault(name):
        if name==stage:raise InterruptedError('explicit local serializer kill fixture')
    monkeypatch.setattr(worker,'_checkpoint_stage',fault)
    with pytest.raises(InterruptedError):publish(store,epoch=1,index=0)
    pointer=store.folder/'latest.checkpoint.json'
    after_commit=stage in ('after_pointer_replace','after_pointer_directory_fsync')
    if previous or after_commit:
        selected=resolve(store)
        assert selected['receipt']['updates']==(63 if after_commit else 50)
        assert selected['payload_bytes_reverified'] is True
    else:assert not pointer.exists()
    for path,raw in old_bytes.items():assert Path(path).read_bytes()==raw


def test_complete_uncommitted_orphan_pair_cannot_be_resumed(store,monkeypatch):
    old=publish(store)
    def fault(name):
        if name=='after_commit_fsync':raise InterruptedError('before atomic selection')
    monkeypatch.setattr(worker,'_checkpoint_stage',fault)
    with pytest.raises(InterruptedError):publish(store,epoch=1,index=0)
    orphan=next(path for path in (store.folder/'checkpoints').glob('*.pth') if str(path)!=old['path'])
    assert orphan.with_suffix('.receipt.json').is_file() and orphan.with_suffix('.commit.json').is_file()
    with pytest.raises(ValueError,match='uncommitted_generation'):
        worker._published_training_payload(orphan,worker.file_hash(orphan))
    assert resolve(store)['sha256']==old['sha256']


def test_pointer_commit_and_receipt_bytes_bind_settings_cursor_precision_and_migration(store):
    value=publish(store,metadata='a'*64);selected=resolve(store)
    receipt=selected['receipt'];commit=selected['commit']
    assert receipt['cursor']=={'epoch':0,'index':800} and receipt['updates']==50 and receipt['committed_exposures']==800
    assert receipt['binding']==store.binding and receipt['settings_sha256']==store.settings.fingerprint
    assert receipt['migration_attestation_sha256']==commit['migration_attestation_sha256']=='a'*64
    for key,expected in worker._precision_evidence().items():assert receipt[key]==commit[key]==expected
    assert selected['sha256']==hashlib.sha256(Path(value['path']).read_bytes()).hexdigest()
    assert store.syncs[0]==store.folder/'checkpoints' and store.syncs[1]==store.folder


@pytest.mark.parametrize('field,value',[('updates',51),('committed_exposures',816),('cursor',{'epoch':1,'index':0}),
    ('settings_sha256','0'*64),('gradients_pending',True),('effective_grad_scaler_scale',True),('publication_source_sha256','0'*64)])
def test_metadata_corruption_fails_instead_of_selecting_a_candidate(store,field,value):
    current=publish(store);path=Path(current['receipt_path']);receipt=json.loads(path.read_bytes());receipt[field]=value
    path.write_text(json.dumps(receipt),encoding='utf-8')
    with pytest.raises(ValueError):resolve(store)


def test_payload_corruption_detected_by_real_bytes_and_raw_reader(store):
    current=publish(store);Path(current['path']).write_bytes(b'x'*current['bytes'])
    with pytest.raises(ValueError,match='payload_sha256_changed'):resolve(store)


def test_retention_keeps_current_previous_and_epoch10_only_and_preserves_commit_lineage(store):
    first=publish(store);second=publish(store,1,0);epoch=publish(store,10,0)
    worker.retain_training_checkpoint(store.folder,10,binding=store.binding,settings_sha256=store.settings.fingerprint)
    previous=publish(store,10,800);current=publish(store,11,0)
    value=worker.prune_training_checkpoints(store.folder,binding=store.binding,settings_sha256=store.settings.fingerprint)
    payloads={str(path) for path in (store.folder/'checkpoints').glob('*.pth')}
    assert payloads=={epoch['path'],previous['path'],current['path']}
    assert not Path(first['receipt_path']).exists() and not Path(second['path']).exists()
    assert len(list((store.folder/'checkpoints').glob('*.commit.json')))==5
    retained=worker.resolve_training_checkpoint(store.folder/'epoch-10.checkpoint.json')
    assert retained['sha256']==epoch['sha256'] and len(value['kept_generation_ids'])==3


def test_named_pointer_cannot_publish_wrong_epoch_or_replace_previous_selection(store):
    publish(store)
    with pytest.raises(ValueError,match='retained_epoch_changed'):
        worker.retain_training_checkpoint(store.folder,10,binding=store.binding,settings_sha256=store.settings.fingerprint)
    publish(store,10,0)
    worker.retain_training_checkpoint(store.folder,10,binding=store.binding,settings_sha256=store.settings.fingerprint)
    before=(store.folder/'epoch-10.checkpoint.json').read_bytes()
    with pytest.raises(ValueError,match='concurrent_writer'):
        worker.retain_training_checkpoint(store.folder,10,binding=store.binding,settings_sha256=store.settings.fingerprint)
    assert (store.folder/'epoch-10.checkpoint.json').read_bytes()==before


def test_nonadvancing_cursor_or_unknown_store_entry_never_overwritten_or_deleted(store):
    old=publish(store);pointer=(store.folder/'latest.checkpoint.json').read_bytes()
    with pytest.raises(ValueError,match='nonadvancing'):publish(store)
    assert (store.folder/'latest.checkpoint.json').read_bytes()==pointer
    foreign=store.folder/'checkpoints'/'unrecognized';foreign.write_bytes(b'keep')
    with pytest.raises(ValueError,match='unrecognized_store_entry'):
        worker.prune_training_checkpoints(store.folder,binding=store.binding,settings_sha256=store.settings.fingerprint)
    assert foreign.read_bytes()==b'keep' and Path(old['path']).exists()


def test_frozen_probe_serializer_and_every_model_math_definition_are_unchanged():
    from mnc_harness.adapters import dfine_worker_v4 as old
    assert hashlib.sha256(Path(old.__file__).read_bytes()).hexdigest()=='1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e'
    def defs(path):return {n.name:n for n in ast.parse(Path(path).read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef)}
    previous,new=defs(old.__file__),defs(worker.__file__)
    assert {name for name in previous if ast.dump(previous[name])!=ast.dump(new[name])}=={'_save_checkpoint','_restore_checkpoint','train','predict'}
    probe=deepcopy(new['_save_probe_checkpoint']);probe.name='_save_checkpoint'
    assert ast.dump(probe)==ast.dump(previous['_save_checkpoint'])
    ast.parse(Path(worker.__file__).read_text(encoding='utf-8'),feature_version=(3,10))


def test_training_save_and_strict_restore_preserve_model_optimizer_rng_cursor_and_disabled_scaler(store,monkeypatch):
    events={};torch=SimpleNamespace(is_tensor=lambda _:False,get_rng_state=lambda:[1,2,3],
        cuda=SimpleNamespace(get_rng_state_all=lambda:[[4,5,6]],set_rng_state_all=lambda value:events.update(cuda_rng=value)),
        set_rng_state=lambda value:events.update(torch_rng=value))
    def save(value,stream):stream.write(json.dumps(value).encode())
    def load(path,**kwargs):
        assert kwargs=={'map_location':'cpu','weights_only':True};return json.loads(Path(path).read_bytes())
    torch.save=save;torch.load=load
    model=SimpleNamespace(state_dict=lambda:{'synthetic_parameter':17},load_state_dict=lambda value,strict:events.update(model=value,strict=strict))
    optimizer=SimpleNamespace(state_dict=lambda:{'state':{'synthetic_moment':21}},load_state_dict=lambda value:events.update(optimizer=value))
    scaler=SimpleNamespace(state_dict=lambda:{},load_state_dict=lambda value:events.update(scaler=value))
    state=worker._save_checkpoint(torch,store.folder/'latest.pth',model,optimizer,scaler,binding=store.binding,
        settings=store.settings,cursor={'epoch':1,'index':0},updates=63,exposures=998)
    selected=resolve(store)
    monkeypatch.setattr(worker.random,'setstate',lambda value:events.update(python_rng=value))
    restored=worker._restore_checkpoint(torch,Path(selected['path']),model,optimizer,scaler,binding=store.binding,settings=store.settings)
    assert restored==({'epoch':1,'index':0},63,998)
    assert events['model']==state['model'] and events['optimizer']==state['optimizer'] and events['scaler']=={}
    assert events['torch_rng']==[1,2,3] and events['cuda_rng']==[[4,5,6]] and events['strict'] is True
    assert events['python_rng']==json.loads(json.dumps(state['python_rng']))
    assert selected['receipt']['settings_sha256']==store.settings.fingerprint and state['checkpoint_protocol']==worker.CHECKPOINT_PROTOCOL


@pytest.mark.parametrize('fault',['serializer','payload_fsync','pointer_replace'])
def test_real_io_errors_preserve_prior_selected_payload(store,monkeypatch,fault):
    old=publish(store);before=(store.folder/'latest.checkpoint.json').read_bytes()
    if fault=='serializer':
        def serialize(stream):stream.write(b'partial');raise OSError('explicit serialization interruption')
    else:serialize=lambda stream:stream.write(b'next payload')
    if fault=='payload_fsync':monkeypatch.setattr(worker.os,'fsync',lambda *_:(_ for _ in ()).throw(OSError('own fsync failure')))
    if fault=='pointer_replace':
        original=Path.replace
        def replace(path,target):
            if Path(target).name=='latest.checkpoint.json':raise PermissionError('own pointer write failed')
            return original(path,target)
        monkeypatch.setattr(Path,'replace',replace)
    with pytest.raises(OSError):
        worker.publish_training_checkpoint(store.folder,serialize,binding=store.binding,settings_sha256=store.settings.fingerprint,
            cursor={'epoch':1,'index':0},updates=63,exposures=998)
    assert (store.folder/'latest.checkpoint.json').read_bytes()==before and resolve(store)['sha256']==old['sha256']


def test_resume_rejects_changed_semantic_binding_and_unpublished_legacy_pair(store):
    current=publish(store)
    with pytest.raises(ValueError,match='receipt_invalid'):
        worker._published_training_payload(Path(current['path']),current['sha256'],binding={'other_source':True})
    legacy=store.folder/'latest.pth';legacy.write_bytes(b'legacy')
    with pytest.raises(ValueError,match='generation_path_required'):worker._published_training_payload(legacy,worker.file_hash(legacy))


def test_retention_cannot_delete_another_uuid_or_mutate_retained_named_pointer(store,tmp_path):
    publish(store,10,0);worker.retain_training_checkpoint(store.folder,10,binding=store.binding,settings_sha256=store.settings.fingerprint)
    named=(store.folder/'epoch-10.checkpoint.json').read_bytes()
    outside=tmp_path.parent/(tmp_path.name+'-another-owned-uuid');outside.mkdir();foreign=outside/'keep.pth';foreign.write_bytes(b'preserved')
    publish(store,11,0);publish(store,12,0)
    worker.prune_training_checkpoints(store.folder,binding=store.binding,settings_sha256=store.settings.fingerprint)
    assert foreign.read_bytes()==b'preserved' and (store.folder/'epoch-10.checkpoint.json').read_bytes()==named


def test_metadata_only_resolution_still_rejects_missing_payload_and_never_claims_rehash(store):
    value=publish(store)
    summary=worker.resolve_training_checkpoint(store.folder/'latest.checkpoint.json',verify_payload=False)
    assert summary['payload_bytes_reverified'] is False
    Path(value['path']).unlink()
    with pytest.raises(FileNotFoundError):worker.resolve_training_checkpoint(store.folder/'latest.checkpoint.json',verify_payload=False)


def test_directory_sync_happens_before_atomic_selection_and_after_replacement(store,monkeypatch):
    events=[]
    monkeypatch.setattr(worker,'_checkpoint_sync_directory',lambda path:events.append(('sync',Path(path).name)))
    monkeypatch.setattr(worker,'_checkpoint_stage',lambda stage:events.append(('stage',stage)))
    publish(store)
    assert events.index(('sync','checkpoints'))<events.index(('stage','before_pointer_replace'))
    assert events.index(('stage','after_pointer_replace'))<events.index(('sync',store.folder.name))


def test_noncanonical_or_escape_pointer_paths_reject_before_any_outside_file_read(store):
    publish(store);pointer=store.folder/'latest.checkpoint.json';value=json.loads(pointer.read_bytes())
    value['commit']['path']='../foreign.commit.json';pointer.write_text(json.dumps(value),encoding='utf-8')
    with pytest.raises(ValueError,match='relative_pin_invalid'):resolve(store)


def test_restore_rejects_payload_internal_counters_that_disagree_with_valid_published_metadata(store,monkeypatch):
    state={'schema_version':1,'purpose':'training','binding':store.binding,'settings':asdict(store.settings),
        'gradients_pending':False,'checkpoint_protocol':worker.CHECKPOINT_PROTOCOL,'scaler':{},
        'cursor':{'epoch':1,'index':0},'updates':63,'committed_exposures':998,**worker._precision_evidence()}
    value=worker.publish_training_checkpoint(store.folder,lambda stream:stream.write(json.dumps(state).encode()),
        binding=store.binding,settings_sha256=store.settings.fingerprint,cursor={'epoch':0,'index':800},updates=50,exposures=800)
    torch=SimpleNamespace(load=lambda *a,**k:state)
    with pytest.raises(ValueError,match='internal_counters_changed'):
        worker._restore_checkpoint(torch,Path(value['path']),None,None,None,binding=store.binding,settings=store.settings)
