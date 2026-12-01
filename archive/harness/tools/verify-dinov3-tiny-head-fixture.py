"""Read-only replay of the frozen actual CPU fixture; no model/WSL/process run.

Reconstructs the exact reviewed isolation provider and calls its unchanged
retained cleanup validator. Does not rehash or import the 891 MB ML runtime.
"""
from __future__ import annotations
import argparse,hashlib,json,math,os,re,sys
from pathlib import Path
from types import ModuleType,SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
LAUNCHER=('tools/run-dinov3-tiny-head-fixture.py','69cabbc6cb0d3848b96282f5ef4244f1a89e3147432fba3aa92ea894be68b95c')
REPORT=('qa-output/dinov3-tiny-cpu-fixture-00000000-0000-4000-8000-fa9b11c0cba2.json','b2982cc3ac133e5edc2fb3aaba1fb3070446c681d942ddd68bad8da321914547')
RUN=ROOT/'runtime/os-isolation/dinov3-tiny-cpu-fixture-v1/00000000-0000-4000-8000-fa9b11c0cba2'
RECEIPT=('workers/00000000-0000-4000-8000-f6c25ba20162/receipt.json','9e52905a793c6c6d2ece3cc6ca7afe09128d76614f040660ae7dfaf7d05fecef')
REQUEST_SHA256='c0db434a9211c1241c5766a91e280a52dec319f2ebe0b9bfb070b1865274bf33'
MANIFEST_SHA256='cc9580847a6d7bb7d0d233b8e85a2cc45e0d5a3df93f4fc9fc97f737032d629c'
OUTPUT_MANIFEST=('output/output-manifest.json','1ee81129882399eb708fe6d418e22d37231619cf53b0047624eab4f49a6d7462')
METRICS=('output/tiny-metrics.json','23e4241d65d132f57a21a1f99689ad97cd741fc149f3dbdad7c7eafbb4f8adad')
HEAD=('output/tiny-head.pth','f2b16ef7c870b5f4acfcc8452c9490de7f4d81726df424e2124434eebbbac3ba')
DERIVED_SHA256='857d337550e83b4abfa00eddd6efbcd8eb8ea32fb8b60865d5e8ee8b148879e3'

def require(ok,code):
    if ok is not True:raise ValueError('DINO_CPU_fixture_replay_'+code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def plain(path):
    path=Path(path).absolute()
    for node in (path,*path.parents):
        require(not node.is_symlink() and not (node.exists() and getattr(node.lstat(),'st_file_attributes',0)&0x400),'path_alias')
    return path
def identity(st):return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_nlink
def checked(path,pin,*,limit=128*1024,retain=True):
    path=plain(path);before=path.stat();require(0<before.st_size<=limit and before.st_nlink==1,'bounded_single_file_required')
    digest=hashlib.sha256();retained=bytearray()
    with path.open('rb') as stream:
        require(identity(os.fstat(stream.fileno()))==identity(before),'opened_file_changed')
        for block in iter(lambda:stream.read(1024**2),b''):
            digest.update(block)
            if retain:retained.extend(block)
        require(identity(os.fstat(stream.fileno()))==identity(before)==identity(path.stat()),'file_changed')
    require(digest.hexdigest()==pin,'frozen_bytes_changed');return bytes(retained) if retain else before.st_size

def load_launcher():
    path=ROOT/LAUNCHER[0];raw=checked(path,LAUNCHER[1]);module=ModuleType('_fixed_DINO_CPU_fixture_launcher_replay');module.__file__=str(path)
    exec(compile(raw,str(path),'exec'),module.__dict__);return module

def retained_provider(launcher):
    base=launcher.pinned(launcher.BASE);derived=launcher.derive_supervisor(base)
    require(sha(derived)==DERIVED_SHA256,'exact_actual_derived_supervisor_required')
    path=RUN/'profile/os_isolation.py';require(checked(path,DERIVED_SHA256)==derived,'retained_supervisor_changed')
    worker=launcher.pinned(launcher.WORKER);require(checked(RUN/'profile/candidate_worker.py',launcher.WORKER[1])==worker,'retained_worker_changed')
    module=ModuleType('mnc_harness._retained_DINO_CPU_fixture_replay');module.__file__=str(path);module.__package__='mnc_harness'
    sys.path.insert(0,str(ROOT));sys.modules[module.__name__]=module
    exec(compile(derived,str(path),'exec'),module.__dict__)
    # Pure registration only; never inspect_linux_ml_bundle or _verify_ml_bundle.
    bundle=module.LinuxMlBundle(launcher.BUNDLE,launcher.BUNDLE_MANIFEST_SHA256,launcher.BUNDLE_TREE_SHA256)
    return module.WslBubblewrapExecutor(distribution=launcher.LINUX['distribution'],bubblewrap_path=ROOT/launcher.LINUX['bubblewrap_path'],
        bubblewrap_sha256=launcher.LINUX['bubblewrap_sha256'],supervisor_sha256=DERIVED_SHA256,linux_python_sha256=launcher.LINUX['linux_python_sha256'],
        seccomp_library_sha256=launcher.LINUX['seccomp_library_sha256'],evidence_ref='qa-output/os-isolation-ml/summary.json',ml_bundle=bundle)

def verify():
    report=json.loads(checked(ROOT/REPORT[0],REPORT[1]));launcher=load_launcher();provider=retained_provider(launcher)
    receipt_path=RUN/RECEIPT[0];receipt=json.loads(checked(receipt_path,RECEIPT[1]))
    executor=SimpleNamespace(runtime_root=RUN/'workers',last_receipt_path=receipt_path,max_cpu_threads=4,memory_limit_mb=4096,timeout_seconds=120)
    require(provider.verify_cleanup_receipt(receipt_path,request_sha256=REQUEST_SHA256,manifest_sha256=MANIFEST_SHA256,cpu_executor=executor) is True,
        'frozen_cleanup_validator_did_not_verify')
    require(report['state']=='actual_tiny_CPU_head_fixture_and_cleanup_verified' and report['source_sha256']==LAUNCHER[1]
        and report['head_sha256']==launcher.HEAD[1] and report['derived_supervisor_sha256']==DERIVED_SHA256 and report['cleanup_verified'] is True
        and report['result_ok'] is True and report['worker_error_code'] is None and Path(report['receipt_path'])==receipt_path
        and report['GPU_used'] is False and report['pretrained_or_real_TRAIN_DEV_used'] is False
        and report['candidate_TRAIN_or_accuracy_qualified'] is False,'actual_report_binding_changed')
    evidence=receipt['linux_evidence'];require(receipt['state']=='succeeded' and receipt['error_code'] is None and evidence['exit_code']==0
        and all(v is True for v in evidence['native_boundary_probe'].values()),'native_boundary_or_worker_failed')
    probe=evidence['ml_runtime_probe'];require(probe['torch']=='2.9.1+cpu' and probe['python_isolated'] is True and probe['python_no_site'] is True
        and probe['reviewed_DINO_fixture_libraries']=={'DINOv3_model_module':'transformers.models.dinov3_vit.modeling_dinov3_vit',
            'torchvision':'0.24.1+cpu','transformers':'4.56.0','preloaded_before_candidate_audit':True},'fixed_native_library_receipt_changed')
    source=launcher.pinned(launcher.HEAD);staged=checked(RUN/'stage/source/src/algorithm.py',sha(source+launcher.FIT_WRAPPER))
    fingerprint=sha(launcher.canonical({'src/algorithm.py':sha(staged)}));manifest=json.loads(checked(RUN/OUTPUT_MANIFEST[0],OUTPUT_MANIFEST[1]))
    metrics_path=RUN/METRICS[0];metrics=json.loads(checked(metrics_path,METRICS[1]));head_bytes=checked(RUN/HEAD[0],HEAD[1],limit=64*1024**2,retain=False)
    require(manifest['phase']=='fit' and manifest['candidate_fingerprint']==fingerprint
        and manifest['files']=={'checkpoint':{'path':'tiny-head.pth','sha256':HEAD[1]},'fit_metrics':{'path':'tiny-metrics.json','sha256':METRICS[1]}}
        and report['metrics']=={'path':str(metrics_path),'sha256':METRICS[1]},'saved_output_binding_changed')
    for key in ('saved_and_weights_only_reloaded','reload_predictions_identical','backbone_gradients_absent','CPU_only'):require(metrics[key] is True,'head_fit_or_reload_not_verified')
    for key in ('CUDA_initialized','pretrained_downloaded','real_TRAIN_or_DEV_used','L_7B_runtime_memory_or_accuracy_qualified'):require(metrics[key] is False,'fixture_scope_changed')
    require(metrics['optimizer_steps']==2 and metrics['head_before']!=metrics['head_after'] and metrics['head_artifact']['sha256']==HEAD[1]
        and metrics['head_artifact']['head_fingerprint']==metrics['head_after'] and metrics['head_artifact']['weights_only_CPU_reload_verified'] is True,'actual_head_update_or_reload_changed')
    losses=metrics['actual_losses'];require(len(losses)==2 and losses[0]['positive_fixture_target'] is True and losses[1]['positive_fixture_target'] is False,'two_actual_fixture_targets_required')
    for row in losses:
        require(set(row['losses'])=={'classification','bbox_regression','bbox_ctrness'} and all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in row['losses'].values())
            and row['gradient_norm_before_clip']>0,'finite_actual_loss_and_gradient_required')
    require(losses[0]['losses']['bbox_regression']>0 and losses[0]['losses']['bbox_ctrness']>0,'positive_actual_box_supervision_required')
    return {'schema_version':1,'state':'retained_tiny_CPU_OS_cleanup_and_head_artifact_verified','report':{'path':REPORT[0],'sha256':REPORT[1]},
        'receipt':{'path':str(receipt_path),'sha256':RECEIPT[1]},'frozen_cleanup_validator_result':True,'metrics_sha256':METRICS[1],'saved_head_sha256':HEAD[1],
        'saved_head_bytes':head_bytes,'optimizer_steps':2,'positive_bbox_regression_loss':losses[0]['losses']['bbox_regression'],
        'remaining_processes':0,'remaining_namespace_processes':0,'no_new_process_WSL_model_or_runtime_tree_hash':True,
        'retained_evidence_not_fresh_live_process_observation':True,'candidate_TRAIN_or_accuracy_qualified':False}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.parse_args(argv)
    value=verify();path=ROOT/'qa-output/dinov3-tiny-cpu-fixture-aa373591-independent-replay.json'
    require(not path.exists(),'existing_replay_preserved');path.write_bytes(json.dumps(value,sort_keys=True,separators=(',',':')).encode())
    print(json.dumps({'state':value['state'],'report':str(path),'sha256':sha(path.read_bytes())}));return 0
if __name__=='__main__':raise SystemExit(main())
