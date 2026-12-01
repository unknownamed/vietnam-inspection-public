"""Screening scope over the existing read-only DINO guard; protections unchanged."""
from __future__ import annotations
import hashlib,sys
from pathlib import Path
from types import ModuleType

BASE=('mnc_harness/dinov3_comparison_guard_v1.py','b45f2e7cf4547afe3af7a4fd58287548b09dd8121c791255b6a0bb2bbf64e9b0')
RACE=('mnc_harness/dinov3_L_train_guard_v5.py','2dcd409e00ee99ccdc75041c5b68eb0a77315f340554ceb58272e04265ad9911')
WORKER_SHA256='8abd4e95230069ac77c8d7c52a7481904a36564487b0679b4e825d511a48a6df'
CANDIDATE='dinov3-l-lvd-same-boxhead-control-v1';SCOPE='dinov3_L_CPUqualified483_readonly_DEV_screen32_v1'
REGISTRATION_SHA256='3bdf25a3e0399ce48d38074a2bf929104650269f0c66f0dd02eca7169d14d641'

def source(path,pin,name):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('DINO_screen_guard_basis_changed')
    m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m

def load_namespace(base_path,wrapper_path):
    here=Path(wrapper_path).absolute();basis=here.with_name('comparison-guard-basis.py');race=here.with_name('ordering-race-basis.py')
    if not basis.exists():basis=here.parents[1]/BASE[0]
    if not race.exists():race=here.parents[1]/RACE[0]
    adapter=source(basis,BASE[1],'_screen_guard_comparison_basis');fix=source(race,RACE[1],'_screen_guard_ordering_basis')
    adapter.SCOPE=SCOPE;adapter.WORKER_SHA256=WORKER_SHA256;adapter.REGISTRATIONS[CANDIDATE]=REGISTRATION_SHA256
    guard=adapter.load_namespace(base_path,here,CANDIDATE);original=guard._create_quiescence_pacer
    def create(spec,worker,baseline):
        pacer=original(spec,worker,baseline);protocol,_,_=guard._quiescence_modules(spec)
        return fix.wrap_pacer(pacer,protocol)
    guard._create_quiescence_pacer=create;return guard

_IMPORTED_NAMESPACE=None
def __getattr__(name):
    if name.startswith('__'):raise AttributeError(name)
    global _IMPORTED_NAMESPACE
    if _IMPORTED_NAMESPACE is None:_IMPORTED_NAMESPACE=load_namespace(Path(__file__).with_name('frozen-runtime-guard.py'),Path(__file__))
    return getattr(_IMPORTED_NAMESPACE,name)

def main():
    if len(sys.argv)!=3 or sys.argv[1] not in ('--guardian','--owned-worker'):raise ValueError('DINO_screen_guard_entry_required')
    cwd=Path(sys.argv[2]).absolute().parent
    return load_namespace(cwd/'frozen-runtime-guard.py',Path(__file__)).main()
if __name__=='__main__':raise SystemExit(main())
