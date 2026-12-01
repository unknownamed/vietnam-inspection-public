"""Complete generated artifact reader + final cleanup, explicit OS fixtures.

Reads real small private temporary bytes. UID/mode/kernel/NVML facts are explicit
portable fixtures, never evidence of actual lab enforcement or cleanup.
"""
import ast
import dataclasses
import hashlib
import json
import os
from pathlib import Path
import stat
from types import SimpleNamespace
import time

import pytest

from mnc_harness import dfine_audit_reader as reader
from test_dfine_post_audit_identity_contract import source


def test_combined_published_metadata_progress_and_final_guardian_recheck(tmp_path):
    folder=tmp_path/'own-fixture';out=folder/'training';store=out/'checkpoints';store.mkdir(parents=True)
    generation='checkpoint-u00000189-'+'a'*32
    payload=b'explicit inert checkpoint byte fixture';(store/(generation+'.pth')).write_bytes(payload)
    sidecar={'purpose':'training','updates':189,'committed_exposures':2994,'cursor':{'epoch':3,'index':0}}
    def record(path,value):
        raw=reader.canonical(value);path.write_bytes(raw)
        return {'path':str(path.relative_to(out)).replace('\\','/'),'sha256':reader.digest(raw),'bytes':len(raw)}
    side=record(store/(generation+'.receipt.json'),sidecar)
    commit=record(store/(generation+'.commit.json'),{'receipt':side,
        'payload':{'path':'checkpoints/'+generation+'.pth','sha256':reader.digest(payload),'bytes':len(payload)},'previous_commit':None})
    pointer={'generation_id':generation,'commit':commit}
    record(out/'latest.checkpoint.json',pointer)
    rows=[{'event':'attempt_started','attempt_id':'b'*32,'updates':63},
        {'event':'crop_exposed','attempt_id':'b'*32,'epoch':1,'index':0,'sample_id':'explicit-opaque-fixture'},
        {'event':'optimizer_committed','attempt_id':'b'*32,'updates':189,'committed_exposures':2994}]
    journal=b''.join(reader.canonical(row)+b'\n' for row in rows);(out/'progress.jsonl').write_bytes(journal)
    def normalized(st):
        # This portable fixture supplies Linux-style private metadata. Windows
        # may publish deferred NTFS timestamp updates between path and FD reads
        # after setup writes; it is not an actual Linux timestamp proof. Keep
        # real inode/device/size and bytes, with explicit stable fixture times.
        return SimpleNamespace(st_dev=st.st_dev,st_ino=st.st_ino,st_uid=1015,
            st_mode=(stat.S_IFDIR|0o700) if stat.S_ISDIR(st.st_mode) else (stat.S_IFREG|0o600),
            st_nlink=1,st_size=st.st_size,st_mtime_ns=30,st_ctime_ns=40)
    class OwnedPath:
        def __init__(self,path):self.path=path.path if isinstance(path,OwnedPath) else Path(path)
        def __truediv__(self,p):return OwnedPath(self.path/p)
        @property
        def parent(self):return OwnedPath(self.path.parent)
        @property
        def name(self):return self.path.name
        def exists(self):return False if str(self.path).replace('\\','/').startswith('/sys/') else self.path.exists()
        def is_symlink(self):return self.path.is_symlink()
        def lstat(self):return normalized(self.path.lstat())
        def glob(self,pattern):return [OwnedPath(p) for p in self.path.glob(pattern)]
        def __fspath__(self):return str(self.path)
        def __str__(self):return str(self.path)
    fixture_os=SimpleNamespace(O_RDONLY=os.O_RDONLY,O_NOFOLLOW=0,O_NONBLOCK=0,
        POSIX_FADV_SEQUENTIAL=0,POSIX_FADV_DONTNEED=0,
        open=lambda p,flags:os.open(os.fspath(p),os.O_RDONLY|getattr(os,'O_BINARY',0)),
        fdopen=os.fdopen,fstat=lambda fd:normalized(os.fstat(fd)),posix_fadvise=lambda *args:None)
    def content(path,limit,expected=None):
        raw=Path(os.fspath(path)).read_bytes();assert len(raw)<=limit
        if expected is not None:assert reader.digest(raw)==expected
        return raw
    class Nvml:
        def close(self):pass
    @dataclasses.dataclass
    class Snapshot:
        explicit_fixture:bool=True
    def absent(pid):raise FileNotFoundError('explicit owned identity absent fixture')
    guardian=SimpleNamespace(pid=123,start_ticks=456,cgroup='/user.slice/user-1015.slice/own.service',key=(123,456))
    def namespace():
        return {'folder':OwnedPath(folder),'audit':{},'identity':guardian,'pathlib':SimpleNamespace(Path=OwnedPath),
            'os':fixture_os,'stat':stat,'hashlib':hashlib,'json':json,'time':time,'directory':lambda _:None,
            'host_pressure':lambda:None,'content':content,'io_get':3<<13,'c':{'unit':'own.service',
                'bulk_asset_pins_verified_by_guardian_final_command_check':True},'receipt':{'owned_identity_keys':[]},
            'subprocess':SimpleNamespace(run=lambda *a,**k:SimpleNamespace(stdout='ActiveState=inactive\nLoadState=loaded\n'),PIPE=1,DEVNULL=2),
            'module':SimpleNamespace(read_identity=absent,NvmlReader=Nvml,read_resources=lambda _:Snapshot()),
            'scan_owned_processes':lambda *a:([],True,[]),'dataclasses':dataclasses,'pressure_max_gap':0.,'pressure_checks':3,
            'source_pins':lambda:True,'signal':SimpleNamespace(alarm=lambda _:None),'print':lambda *a:None}
    original=source();patched=reader.patch_post_audit(original)
    def artifact_reader(text):
        tree=ast.parse(text);start=next(i for i,node in enumerate(tree.body) if isinstance(node,ast.FunctionDef) and node.name=='own_artifact')
        return compile(ast.Module(body=tree.body[start:],type_ignores=[]),'<entire generated artifact reader fixture>','exec')
    baseline=namespace()
    with pytest.raises(AttributeError):exec(artifact_reader(original),baseline)
    actual=namespace();exec(artifact_reader(patched),actual)
    assert actual['identity'] is guardian
    assert actual['audit']['guardian_identity_absent'] is True and actual['audit']['cgroup_members']==[]
    for name in ('checkpoint_pointer','checkpoint_commit','checkpoint_receipt','checkpoint_readback',
            'checkpoint_related_metadata','checkpoint_related_payloads','progress_journal','training_receipt','training_failure_receipts'):
        assert actual['audit'][name]==baseline['audit'][name]
    assert actual['audit']['checkpoint_receipt']['value']==sidecar
    assert actual['audit']['checkpoint_pointer']['value']==pointer
    assert actual['audit']['checkpoint_readback']['sha256']==hashlib.sha256(payload).hexdigest()
    assert actual['audit']['progress_journal']['sha256']==reader.digest(journal)
    assert actual['audit']['progress_journal']['last_optimizer_commit']['updates']==189


def test_generated_module_guardian_binding_no_longer_overwritten_by_artifact_stores():
    patched=reader.patch_post_audit(source())
    stores=[]
    class ModuleStores(ast.NodeVisitor):
        def visit_FunctionDef(self,node):pass
        def visit_Lambda(self,node):pass
        def visit_Name(self,node):
            if isinstance(node.ctx,ast.Store) and node.id=='identity':stores.append(node.lineno)
    ModuleStores().visit(ast.parse(patched))
    assert len(stores)==1  # Initial authenticated guardian ProcessIdentity only.
    assert 'identity=module.ProcessIdentity' in patched.splitlines()[stores[0]-1]
    assert 'def private_identity(st):' in patched  # Scope-limited rename keeps the helper intact.
