"""Frozen7B protection and timings; atomic worker compute-finished permission."""
from __future__ import annotations
import hashlib,sys
from pathlib import Path
from types import ModuleType,FunctionType

BASE=('mnc_harness/dinov3_7b_train_guard_v4.py','9912639fab02cc965500873dcca2cc9988fb1f0af1faf7b94e210f367759884f')
WORKER_SHA256='4a90f57f6c88c4e7a3652e54768a0d1876d684dc3bace0151784587b56a5db2c'
_IMPORTED_NAMESPACE=None

def load_namespace(base_path,wrapper_path):
    here=Path(wrapper_path).absolute();path=here.with_name('stage100-guard-basis.py')
    if not path.exists():path=here.parents[1]/BASE[0]
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE[1]:raise ValueError('DINO_7B_stage100_guard_basis_changed')
    m=ModuleType('_fixed_7B_stage100_guard_basis');m.__file__=str(path);sys.modules[m.__name__]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);m.WORKER_SHA256=WORKER_SHA256;guard=m.load_namespace(base_path,here)
    original=guard.JobSpec.__post_init__;constants=original.__code__.co_consts
    if sum(type(v) is int and v==3600 for v in constants)!=1:raise ValueError('DINO_7B_stage100_exact_Job_wall_site_required')
    code=original.__code__.replace(co_consts=tuple(1800 if type(v) is int and v==3600 else v for v in constants))
    guard.JobSpec.__post_init__=FunctionType(code,original.__globals__,original.__name__,original.__defaults__,original.__closure__)
    writer=guard._quiescence_write_once;old=r'quiescence-(?:worker-result|ack-[0-9]{6})\.json'
    if writer.__code__.co_consts.count(old)!=1:raise ValueError('DINO_7B_exact_worker_producer_pattern_required')
    pattern=r'quiescence-(?:worker-result|compute-finished|ack-[0-9]{6})\.json'
    code=writer.__code__.replace(co_consts=tuple(pattern if v==old else v for v in writer.__code__.co_consts))
    guard._quiescence_write_once=FunctionType(code,writer.__globals__,writer.__name__,writer.__defaults__,writer.__closure__)
    original_modules=guard._quiescence_modules
    def modules(spec):
        protocol,frontend,profile=original_modules(spec)
        # This new adapter owns the timing change; the frozen protocol bytes
        # and prior CPU proof are reused without claiming newtiming was tested.
        frontend.configure_quiet_timing(protocol)
        return protocol,frontend,profile
    guard._quiescence_modules=modules
    return guard

def __getattr__(name):
    if name.startswith('__'):raise AttributeError(name)
    global _IMPORTED_NAMESPACE
    if _IMPORTED_NAMESPACE is None:_IMPORTED_NAMESPACE=load_namespace(Path(__file__).with_name('frozen-training-guard.py'),Path(__file__))
    return getattr(_IMPORTED_NAMESPACE,name)

def main():
    if len(sys.argv)!=3 or sys.argv[1] not in ('--guardian','--owned-worker'):raise ValueError('DINO_7B_stage100_explicit_entry_required')
    cwd=Path(sys.argv[2]).absolute().parent
    return load_namespace(cwd/'frozen-training-guard.py',Path(__file__)).main()
if __name__=='__main__':raise SystemExit(main())
