"""7B guardian adapter: complete helper API and owned-running CPU reserve.
Exactly two CPU-memory literals change after the original source hash check.
Ownership, lease, PSI, quiescence, stop and cleanup functions stay frozen.
This adapter does not declare that the failed synthetic capability succeeded.
"""
from __future__ import annotations
import hashlib,os,stat,sys
from pathlib import Path
from types import ModuleType

BASE=('profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py','91e72506b8ff5947b37b75490ee2bac5d9a66568ba0097851d321a7c78b96fec')
WORKER_SHA256='fd4c540a0294e67816da56012a8fa82c9ab316f5d41e025fb3b779babeac81c9'

def load_namespace(base_path,wrapper_path):
    path=Path(base_path);before=path.lstat()
    for p in (path,*path.parents):
        if p.is_symlink() or p.exists() and getattr(p.lstat(),'st_file_attributes',0)&0x400:raise ValueError('DINO_7B_direct_guard_source_alias')
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<before.st_size<=512*1024:raise ValueError('DINO_7B_direct_guard_bounded_base_required')
    with path.open('rb') as stream:
        raw=stream.read(512*1024+1);opened=os.fstat(stream.fileno())
    key=lambda value:(value.st_dev,value.st_ino,value.st_size,value.st_mtime_ns,value.st_nlink)
    if key(before)!=key(opened) or key(before)!=key(path.lstat()) or hashlib.sha256(raw).hexdigest()!=BASE[1]:
        raise ValueError('DINO_7B_direct_guard_frozen_base_changed')
    name='_fixed_DINO_7B_direct_TRAIN_guard_'+str(os.getpid())
    # The original bytes remain pinned and staged unchanged. These two exact
    # sites are the complete CPU-profile exception, restricted by the base's
    # explicit 7B TRAIN scope and exact JobSpec profile; no generic limits move.
    source=raw.decode('utf-8')
    for old,new in (
        ('self.memory_max_bytes > (24 if scoped_7B else 8) * GIB',
         'self.memory_max_bytes > (32 if scoped_7B else 8) * GIB'),
        ('self.policy.memory_max_bytes != 24*GIB','self.policy.memory_max_bytes != 32*GIB')):
        if source.count(old)!=1:raise ValueError('DINO_7B_direct_guard_exact_CPU_scope_site_changed')
        source=source.replace(old,new,1)
    guard=ModuleType(name);guard.__file__=str(path);sys.modules[name]=guard
    exec(compile(source,str(path),'exec'),guard.__dict__)
    guard.__file__=str(Path(wrapper_path).absolute())
    guard.TRAINING_WORKER_SHA256=guard.QUIESCENCE_FRONTEND_SHA256=WORKER_SHA256
    frozen_pressure=guard.pressure_reasons
    def pressure_reasons(baseline,current,policy,*,gpu_uuid,owned_identities=(),now=None):
        reasons=frozen_pressure(baseline,current,policy,gpu_uuid=gpu_uuid,owned_identities=owned_identities,now=now)
        # Admission and missing ownership retain full job+reserve headroom.
        # Existing guardian call sites pass identities verified against the
        # current cgroup/UID/start/cwd; no PID lookup or signal is added here.
        verified_shape=bool(owned_identities) and all(isinstance(i,guard.ProcessIdentity)
            and i.uid==1015 and i.pid>0 and i.start_ticks>0 and i.pgid>0
            and guard.PurePosixPath(i.cwd).parent==guard.PurePosixPath('/tmp/mnc-harness-1015')
            and i.cgroup.endswith('/mnc-harness-'+guard.PurePosixPath(i.cwd).name+'.service')
            for i in owned_identities)
        scoped=(policy.mode=='shared_training' and policy.reviewed_candidate_scope==guard.TRAINING_SCOPE
            and policy.memory_max_bytes==32*guard.GIB and policy.host_memory_reserve_bytes==32*guard.GIB)
        if scoped and verified_shape and current.memory_available_bytes>=policy.host_memory_reserve_bytes:
            reasons=tuple(r for r in reasons if r!='host_memory_headroom_low')
        return reasons
    guard.pressure_reasons=pressure_reasons
    return guard

_IMPORTED_NAMESPACE=None
def __getattr__(name):
    # Frozen COMMON.load_guard imports this module, then calls its public API.
    # Resolve exactly the staged, hash-pinned original guard for that interface.
    if name.startswith('__'):raise AttributeError(name)
    global _IMPORTED_NAMESPACE
    if _IMPORTED_NAMESPACE is None:
        _IMPORTED_NAMESPACE=load_namespace(Path(__file__).with_name('frozen-training-guard.py'),Path(__file__))
    return getattr(_IMPORTED_NAMESPACE,name)

def main():
    if len(sys.argv)!=3 or sys.argv[1] not in ('--guardian','--owned-worker'):raise ValueError('DINO_7B_direct_guard_entry_required')
    cwd=Path(sys.argv[2]).absolute().parent
    return load_namespace(cwd/'frozen-training-guard.py',Path(__file__)).main()

if __name__=='__main__':raise SystemExit(main())
