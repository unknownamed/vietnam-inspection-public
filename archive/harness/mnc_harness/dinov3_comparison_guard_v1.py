"""Small fixed-namespace adapter; resource/lease/kernel/cleanup code stays frozen.

The shared_training mode is the existing protected execution envelope. Its new
explicit scope authorizes read-only prediction, never TRAIN or accuracy claims.
Registration remains inert until Root pins actual completed four-phase evidence.
"""
from __future__ import annotations
import hashlib,json,os,stat,sys
from pathlib import Path
from types import ModuleType

REGISTRATIONS={'dinov3-l-lvd-same-boxhead-control-v1':None,'dinov3-7b-lvd-boxhead-v1':None}
WORKER_SHA256='92da3cf026deb901397cec04386eca5cc69c1dedb802f7654b88299a26eac4f5'
SCOPE='dinov3_completed_heads_readonly_OOF_then_DEV_prediction_v1'
BASES={
 'dinov3-l-lvd-same-boxhead-control-v1':('profiles/dinov3-L-train-v2/mnc_harness/lab_candidate_guard.py',
  'cca2f11c1254256091c6fd36591b2ef413c95c08fe125508fbc70b423043eb6d','lab-dinov3-L-train-v1.py','GPU-00000000-0000-4000-8000-10eaa1d94080'),
 'dinov3-7b-lvd-boxhead-v1':('profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py',
  '91e72506b8ff5947b37b75490ee2bac5d9a66568ba0097851d321a7c78b96fec','lab-dinov3-7b-train-v1.py','GPU-00000000-0000-4000-8000-0e268598bb1e')}

def load_namespace(base_path,wrapper_path,candidate_id):
    """Load exact stdlib-only source into a private namespace, with six bindings.

    No guardian is launched and no policy is admitted by this metadata function.
    Original runtime and process-control functions retain their code objects.
    """
    if candidate_id not in BASES:raise ValueError('DINO_eval_fixed_candidate_required')
    path=Path(base_path);before=path.lstat()
    for p in (path,*path.parents):
        if p.is_symlink() or p.exists() and getattr(p.lstat(),'st_file_attributes',0)&0x400:raise ValueError('DINO_eval_source_alias')
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<before.st_size<=512*1024:raise ValueError('DINO_eval_bounded_base_required')
    with path.open('rb') as f:raw=f.read(512*1024+1);opened=os.fstat(f.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    if key(before)!=key(opened) or key(before)!=key(path.lstat()) or hashlib.sha256(raw).hexdigest()!=BASES[candidate_id][1]:raise ValueError('DINO_eval_frozen_base_changed')
    name='_fixed_DINO_eval_guard_'+candidate_id.replace('-','_')+'_'+str(os.getpid())
    g=ModuleType(name);g.__file__=str(path);sys.modules[name]=g;exec(compile(raw,str(path),'exec'),g.__dict__)
    # __file__ is the reviewed wrapper actually launched by systemd; the entire
    # frozen base is independently pinned in every command and reverified later.
    g.__file__=str(Path(wrapper_path).absolute());g.TRAINING_SCOPE=SCOPE
    g.TRAINING_WORKER_SHA256=g.QUIESCENCE_FRONTEND_SHA256=WORKER_SHA256
    g.QUIESCENCE_GPU_UUID=BASES[candidate_id][3]
    g.EVALUATION_REGISTRATION_SHA256=REGISTRATIONS[candidate_id];g.EVALUATION_CANDIDATE_ID=candidate_id
    g.EVALUATION_ENTRYPOINT=BASES[candidate_id][2]
    def modules(spec):
        pin=spec.command.quiescence_profile_pin
        g._quiescence_require(pin is not None and pin[0]==spec.cwd+'/quiescence-profile.json','profile_pin_required')
        p=g._runtime_json(g._runtime_bytes(pin[0],spec.own_uid,limit=32768,expected_sha256=pin[1]))
        keys={'schema_version','purpose','execution_scope','protocol_sha256','worker_sha256','candidate_source_sha256',
            'gpu_uuid','policy_sha256','cpu_protocol_parent_sha256','cpu_protocol_report'}
        g._quiescence_require(type(p) is dict and set(p)==keys and p['schema_version']==1
            and p['purpose']=='reviewed_DINO_readonly_comparison_quiescence_profile_v1' and p['execution_scope']==SCOPE
            and spec.policy.mode=='shared_training' and spec.command.training_scope==SCOPE
            and spec.command.entrypoint==spec.cwd+'/'+g.EVALUATION_ENTRYPOINT
            and spec.command.entrypoint_sha256==p['worker_sha256']==WORKER_SHA256
            and p['gpu_uuid']==spec.gpu_uuid==g.QUIESCENCE_GPU_UUID and p['policy_sha256']==spec.policy.fingerprint
            and p['protocol_sha256']==g.QUIESCENCE_PROTOCOL_SHA256
            and p['candidate_source_sha256']=='8d7a48e061d75e82e7f438d5bc8f6e259b545cc1e97ed1a132e8e31365d5cf62'
            and dict(spec.command.readonly_file_pins).get(spec.cwd+'/fixed-head.py')==p['candidate_source_sha256'],'exact_readonly_DINO_profile_required')
        protocol=g._quiescence_load(spec,'quiescence-protocol.py',g.QUIESCENCE_PROTOCOL_SHA256,'protocol')
        frontend=g._quiescence_load(spec,g.EVALUATION_ENTRYPOINT,WORKER_SHA256,'readonly_prediction')
        return protocol,frontend,p
    g._quiescence_modules=modules
    return g

def main():
    if len(sys.argv)!=3 or sys.argv[1] not in ('--guardian','--owned-worker'):raise ValueError('DINO_eval_explicit_guard_entry_required')
    cwd=Path(sys.argv[2]).absolute().parent;source=cwd/'frozen-runtime-guard.py'
    digest=hashlib.sha256(source.read_bytes()).hexdigest();candidates=[k for k,v in BASES.items() if v[1]==digest]
    if len(candidates)!=1:raise ValueError('DINO_eval_fixed_runtime_guard_required')
    return load_namespace(source,Path(__file__),candidates[0]).main()

if __name__=='__main__':raise SystemExit(main())
