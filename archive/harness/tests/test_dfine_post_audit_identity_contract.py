"""Frozen source fault reproduction; no SSH, model, GPU or production edits."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
from types import ModuleType,SimpleNamespace
import sys
import pytest

PROJECT=Path(__file__).parents[1]
FROZEN='1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'


def source():
    path=PROJECT/'tools/run-lab-dfine-train-v5.py';raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==FROZEN
    module=ModuleType('_read_only_expanded_audit_source');module.__file__=str(path);sys.modules[module.__name__]=module
    exec(compile(raw,str(path),'exec'),module.__dict__);module.load_fit_parent()
    return module.POST_AUDIT


def progress_only(text):
    nodes=ast.parse(text).body
    start=next(i for i,n in enumerate(nodes) if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=="audit['progress_journal']")
    end=next(i for i in range(start,len(nodes)) if isinstance(nodes[i],ast.Expr) and
        isinstance(nodes[i].value,ast.Call) and ast.unparse(nodes[i].value.func)=='host_pressure')
    return compile(ast.Module(body=nodes[start:end],type_ignores=[]),'<explicit progress-only fixture>','exec')


def fixture_namespace(tmp_path):
    folder=tmp_path/'own-fixture';(folder/'training').mkdir(parents=True);path=folder/'training/progress.jsonl'
    rows=[{'event':'attempt_started','attempt_id':'f'*32,'updates':63,'cursor':{'epoch':1,'index':0}},
        {'event':'crop_exposed','attempt_id':'f'*32,'epoch':1,'index':0,'sample_id':'opaque-fixture'},
        {'event':'optimizer_committed','attempt_id':'f'*32,'updates':64,'committed_exposures':1014}]
    data=b''.join(json.dumps(row).encode()+b'\n' for row in rows);path.write_bytes(data)
    # Explicit portable metadata fixture, not a Linux UID/FD enforcement claim.
    value=SimpleNamespace(st_dev=1,st_ino=2,st_uid=1015,st_mode=stat.S_IFREG|0o600,st_nlink=1,
        st_size=len(data),st_mtime_ns=3,st_ctime_ns=4)
    class OwnedPath:
        def __init__(self,p):self.path=Path(p)
        def __truediv__(self,other):return OwnedPath(self.path/other)
        @property
        def parent(self):return OwnedPath(self.path.parent)
        def exists(self):return self.path.exists()
        def lstat(self):assert self.path==path;return value
        def __fspath__(self):return str(self.path)
        def __str__(self):return str(self.path)
    fixture_os=SimpleNamespace(O_RDONLY=os.O_RDONLY,O_NOFOLLOW=0,O_NONBLOCK=0,POSIX_FADV_SEQUENTIAL=0,POSIX_FADV_DONTNEED=0,
        open=lambda p,flags:os.open(os.fspath(p),os.O_RDONLY),fdopen=os.fdopen,fstat=lambda fd:value,posix_fadvise=lambda *a:None)
    guardian=SimpleNamespace(pid=100,start_ticks=200,cgroup='/user.slice/own-fixture.service')
    return {'folder':OwnedPath(folder),'audit':{},'identity':guardian,'os':fixture_os,'stat':stat,'hashlib':hashlib,
        'json':json,'time':__import__('time'),'directory':lambda _:None,'host_pressure':lambda:None},guardian


def test_exact_actual_source272_is_guardian_attribute_after_progress_name_shadow(tmp_path):
    text=source();remote="c='{}'\n"+text
    assert remote.splitlines()[271].strip()=="group=pathlib.Path('/sys/fs/cgroup')/identity.cgroup.lstrip('/')"
    namespace,guardian=fixture_namespace(tmp_path);exec(progress_only(text),namespace)
    assert namespace['audit']['progress_journal']['event_counts']['optimizer_committed']==1
    assert callable(namespace['identity']) and namespace['identity'] is not guardian
    with pytest.raises(AttributeError):eval("identity.cgroup.lstrip('/')",namespace)


def test_narrow_progress_file_key_rename_preserves_guardian_and_exact_journal_output(tmp_path):
    text=source();fixed=text.replace('identity=lambda s:', 'progress_file_identity=lambda s:')
    fixed=fixed.replace('identity(st)','progress_file_identity(st)').replace('identity(os.fstat(stream.fileno()))',
        'progress_file_identity(os.fstat(stream.fileno()))').replace('identity(journal.lstat())','progress_file_identity(journal.lstat())')
    old,guardian1=fixture_namespace(tmp_path/'old');new,guardian2=fixture_namespace(tmp_path/'new')
    exec(progress_only(text),old);exec(progress_only(fixed),new)
    assert new['identity'] is guardian2 and eval("identity.cgroup.lstrip('/')",new)=='user.slice/own-fixture.service'
    for key in ('sha256','bytes','event_counts','first_attempt','last_optimizer_commit','last_recorded_exposure','partial_tail_bytes'):
        assert old['audit']['progress_journal'][key]==new['audit']['progress_journal'][key]
    # The proposed repair changes only four progress-file key expressions.
    assert fixed.replace('progress_file_identity','identity')==text
