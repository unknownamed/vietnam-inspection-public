"""L-only quiet ACK ordering correction with explicit old checkpoint lineage.

The old protocol and CPU receipt remain the protocol basis. They do not qualify
this new execution wrapper. No sample is counted or released on a pre-ACK read.
"""
from __future__ import annotations
import hashlib,os,stat,sys
from pathlib import Path
from types import ModuleType

BASE=('profiles/dinov3-L-train-v2/mnc_harness/lab_candidate_guard.py','cca2f11c1254256091c6fd36591b2ef413c95c08fe125508fbc70b423043eb6d')
WORKER='26143050faf33f2e89703edb52503f5714ce84860e40f0175e384ec671697417'
RUN='00000000-0000-4000-8000-bcd81b68f633'

def require(ok,code):
    if ok is not True:raise ValueError('DINO_L5_guard_'+code)

def wrap_pacer(pacer,protocol):
    original=pacer.observe
    def observe(snapshot,*,owned_gpu_keys):
        try:return original(snapshot,owned_gpu_keys=owned_gpu_keys)
        except ValueError as error:
            if str(error)!='lab_quiescence_quiet_gpu_snapshot_unknown':raise
            now=pacer.clock();ack=pacer.ack;worker=pacer.binding['worker'];key=tuple(worker[k] for k in ('pid','uid','start_ticks'))
            selected=next((g for g in snapshot.gpus if g.uuid==pacer.binding['gpu_uuid']),None)
            defer=(ack is not None and snapshot.gpu_telemetry_complete is True and snapshot.boot_id==pacer.binding['boot_id']
                and protocol.finite(now) and protocol.finite(snapshot.observed_monotonic)
                and 0<=now-snapshot.observed_monotonic<=protocol.SAMPLE_GAP_SECONDS
                and snapshot.observed_monotonic<ack['drained_monotonic'] and key in owned_gpu_keys
                and selected is not None and type(selected.utilization_percent) is int and 0<=selected.utilization_percent<=100
                and pacer.samples==0 and pacer.first is None and pacer.last is None)
            if not defer:raise
            # Original observe already validated the ACK, exact owned worker,
            # and absence of another owned producer. Its quiet counters are0.
            return None
    pacer.observe=observe;return pacer

def bridge_state(state,execution_sha):
    """Map this exact execution guard to the immutable pre-existing lineage."""
    identity=(execution_sha,BASE[1],WORKER,RUN);prior=getattr(state,'_L5_explicit_guard_lineage',None)
    if prior is not None:require(prior==identity,'state_bridge_changed');return
    original=state.make_binding
    def make_binding(registration,phase_plan,*,worker_sha256,guard_sha256,state_source_sha256,contract_source_sha256):
        require(registration['run_id']==RUN and worker_sha256==WORKER
            and guard_sha256 in (execution_sha,BASE[1]),'exact_execution_or_legacy_lineage_required')
        return original(registration,phase_plan,worker_sha256=worker_sha256,guard_sha256=BASE[1],
            state_source_sha256=state_source_sha256,contract_source_sha256=contract_source_sha256)
    state.make_binding=make_binding;state._L5_explicit_guard_lineage=identity

def load_namespace(base_path,wrapper_path):
    path=Path(base_path);before=path.lstat()
    for p in (path,*path.parents):
        require(not p.is_symlink() and not (p.exists() and getattr(p.lstat(),'st_file_attributes',0)&0x400),'source_alias')
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=512*1024,'bounded_base_required')
    with path.open('rb') as stream:raw=stream.read(512*1024+1);opened=os.fstat(stream.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    require(key(before)==key(opened)==key(path.lstat()) and hashlib.sha256(raw).hexdigest()==BASE[1],'frozen_base_changed')
    wrapper=Path(wrapper_path).absolute();execution_sha=hashlib.sha256(wrapper.read_bytes()).hexdigest()
    name='_fixed_L5_guard_'+str(os.getpid())+'_'+str(id(raw));guard=ModuleType(name);guard.__file__=str(path);sys.modules[name]=guard
    exec(compile(raw,str(path),'exec'),guard.__dict__);guard.__file__=str(wrapper)
    original_load=guard._quiescence_load
    def quiescence_load(spec,filename,expected,label,**kwargs):
        require(spec.guardian_sha256==execution_sha,'exact_executing_guard_required')
        module=original_load(spec,filename,expected,label,**kwargs)
        if filename=='lab-dinov3-L-train-v1.py' and expected==WORKER:
            packages=module.packages
            def bound_packages(selected_spec):
                require(selected_spec.guardian_sha256==execution_sha,'exact_package_guard_required')
                values=packages(selected_spec);bridge_state(values['dinov3_L_train_state_v1'],execution_sha);return values
            module.packages=bound_packages
        return module
    guard._quiescence_load=quiescence_load
    original_create=guard._create_quiescence_pacer
    def create(spec,worker,baseline):
        pacer=original_create(spec,worker,baseline);protocol,_,_=guard._quiescence_modules(spec)
        return wrap_pacer(pacer,protocol)
    guard._create_quiescence_pacer=create
    guard.L5_EXECUTION_GUARD_SHA256=execution_sha;guard.L5_CHECKPOINT_LINEAGE_GUARD_SHA256=BASE[1]
    return guard

_IMPORTED_NAMESPACE=None
def __getattr__(name):
    if name.startswith('__'):raise AttributeError(name)
    global _IMPORTED_NAMESPACE
    if _IMPORTED_NAMESPACE is None:_IMPORTED_NAMESPACE=load_namespace(Path(__file__).with_name('frozen-training-guard.py'),Path(__file__))
    return getattr(_IMPORTED_NAMESPACE,name)

def main():
    require(len(sys.argv)==3 and sys.argv[1] in ('--guardian','--owned-worker'),'entry_required')
    cwd=Path(sys.argv[2]).absolute().parent
    return load_namespace(cwd/'frozen-training-guard.py',Path(__file__)).main()
if __name__=='__main__':raise SystemExit(main())
