"""Rebind the unchanged protected v4 guardian to the exact first-update worker.

Resource, RAM, PSI, ownership, ACK ordering and cleanup algorithms stay frozen.
"""
from __future__ import annotations
import hashlib,sys
from pathlib import Path
from types import ModuleType

BASE=('mnc_harness/dinov3_7b_train_guard_v4.py','9912639fab02cc965500873dcca2cc9988fb1f0af1faf7b94e210f367759884f')
WORKER_SHA256='83f14870a790d6da2a52bfd8c753c1ef8fb61eead5ebeadda0f364f8f40c3bde'
_IMPORTED_NAMESPACE=None

def load_namespace(base_path,wrapper_path):
    here=Path(wrapper_path).absolute();path=here.with_name('guard-retry-basis.py')
    if not path.exists():path=here.parents[1]/BASE[0]
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE[1]:raise ValueError('DINO_7B_retry5_frozen_guard_changed')
    m=ModuleType('_fixed_7B_retry5_guard_basis');m.__file__=str(path);sys.modules[m.__name__]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);m.WORKER_SHA256=WORKER_SHA256
    return m.load_namespace(base_path,here)

def __getattr__(name):
    if name.startswith('__'):raise AttributeError(name)
    global _IMPORTED_NAMESPACE
    if _IMPORTED_NAMESPACE is None:_IMPORTED_NAMESPACE=load_namespace(Path(__file__).with_name('frozen-training-guard.py'),Path(__file__))
    return getattr(_IMPORTED_NAMESPACE,name)

def main():
    if len(sys.argv)!=3 or sys.argv[1] not in ('--guardian','--owned-worker'):raise ValueError('DINO_7B_retry5_explicit_entry_required')
    cwd=Path(sys.argv[2]).absolute().parent
    return load_namespace(cwd/'frozen-training-guard.py',Path(__file__)).main()
if __name__=='__main__':raise SystemExit(main())
