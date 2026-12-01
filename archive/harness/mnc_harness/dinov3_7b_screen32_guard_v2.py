"""Partial78 read-only scope: TRAIN8 atomic controls, 2.6/7 timing, 2700s job.

The existing policy ceiling remains3600s. Ownership, gap, foreign activity,
memory, PSI and cleanup checks retain their reviewed TRAIN8 behavior.
"""
from __future__ import annotations
import ast,hashlib,sys
from pathlib import Path
from types import ModuleType,FunctionType

BASE=('mnc_harness/dinov3_7b_stage100_guard_v8.py','e63cb29f437788462c18a22e4b6ed9787c11470d42eac06b7b90d607502eae6f')
PROFILE=('mnc_harness/dinov3_comparison_guard_v1.py','b45f2e7cf4547afe3af7a4fd58287548b09dd8121c791255b6a0bb2bbf64e9b0')
WORKER_SHA256='2c5b778473e1eb5f4f32059c7de64a809d8e715ccb5d4cace72461f9728f631c';REGISTRATION_SHA256='b22b89e39c031587e7fe2ae68e3622c1372980d0798c382143419d6639003fce'
SCOPE='dinov3_7B_partial78_readonly_DEV_screen32_v2';CANDIDATE='dinov3-7b-lvd-boxhead-v1';_IMPORTED_NAMESPACE=None

def source(path,pin,name):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('DINO_7B_screen_guard_basis_changed')
    m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m,raw

def load_namespace(base_path,wrapper_path):
    here=Path(wrapper_path).absolute();basis=here.with_name('eval-guard-basis.py');profile=here.with_name('comparison-guard-basis.py')
    if not basis.exists():basis=here.parents[1]/BASE[0]
    if not profile.exists():profile=here.parents[1]/PROFILE[0]
    adapter,_=source(basis,BASE[1],'_screen_7B_stage8_guard');adapter.WORKER_SHA256=WORKER_SHA256
    guard=adapter.load_namespace(base_path,here);guard.TRAINING_SCOPE=SCOPE
    guard.EVALUATION_CANDIDATE_ID=CANDIDATE;guard.EVALUATION_REGISTRATION_SHA256=REGISTRATION_SHA256;guard.EVALUATION_ENTRYPOINT='lab-dinov3-7b-train-v1.py'
    original=guard.JobSpec.__post_init__;constants=original.__code__.co_consts
    if sum(type(v) is int and v==1800 for v in constants)!=1:raise ValueError('DINO_7B_screen_exact_Job_wall_site_required')
    code=original.__code__.replace(co_consts=tuple(2700 if type(v) is int and v==1800 else v for v in constants))
    guard.JobSpec.__post_init__=FunctionType(code,original.__globals__,original.__name__,original.__defaults__,original.__closure__)
    _,raw=source(profile,PROFILE[1],'_screen_7B_profile_basis')
    outer=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='load_namespace')
    modules=next(n for n in outer.body if isinstance(n,ast.FunctionDef) and n.name=='modules')
    namespace={'g':guard,'SCOPE':SCOPE,'WORKER_SHA256':WORKER_SHA256}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[modules],type_ignores=[])),str(profile),'exec'),namespace)
    comparison_modules=namespace['modules']
    def modules(spec):
        protocol,frontend,profile=comparison_modules(spec)
        frontend.configure_quiet_timing(protocol)
        return protocol,frontend,profile
    guard._quiescence_modules=modules;return guard

def __getattr__(name):
    if name.startswith('__'):raise AttributeError(name)
    global _IMPORTED_NAMESPACE
    if _IMPORTED_NAMESPACE is None:_IMPORTED_NAMESPACE=load_namespace(Path(__file__).with_name('frozen-runtime-guard.py'),Path(__file__))
    return getattr(_IMPORTED_NAMESPACE,name)

def main():
    if WORKER_SHA256 is None or REGISTRATION_SHA256 is None:raise ValueError('DINO_7B_screen_partial78_registration_pending')
    if len(sys.argv)!=3 or sys.argv[1] not in ('--guardian','--owned-worker'):raise ValueError('DINO_7B_screen_guard_entry_required')
    cwd=Path(sys.argv[2]).absolute().parent;return load_namespace(cwd/'frozen-runtime-guard.py',Path(__file__)).main()
if __name__=='__main__':raise SystemExit(main())
