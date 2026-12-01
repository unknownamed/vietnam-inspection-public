"""Opt-in actual tiny DINO/FPN/FCOS CPU fixture in the existing OS boundary.

No pretrained weights or project TRAIN/DEV are mounted. The reviewed WSL
supervisor is copied with one narrow trusted-library preload derivative, so its
original bytes and the candidate's authority-denying audit remain unchanged.
"""
from __future__ import annotations
import argparse,ast,hashlib,json,os,sys,time
from pathlib import Path
from types import ModuleType,SimpleNamespace
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
BASE=('mnc_harness/os_isolation.py','5cda9d628deaab73da75e01834d106173f298ca00c4304e6e868888a7a9d6786')
WORKER=('mnc_harness/candidate_worker.py','8ede9799bae395aa40f4310d177759e1b5b2e19279da97bedcd6a175a0386f19')
HEAD=('mnc_harness/dinov3_detection_candidate.py','8d7a48e061d75e82e7f438d5bc8f6e259b545cc1e97ed1a132e8e31365d5cf62')
CONTROLS=('tools/download-dinov3-assets.py','389881f13110227cbe7a63c8001be75f18b03aaca7c0b19c73fe307d145500c4')
BUNDLE=ROOT/'runtime/os-isolation/dinov3-linux-cpu-v1'
# Registered only after the byte-only build has finished and been checked.
BUNDLE_MANIFEST_SHA256='2670955b1e7140f8e6e177f747a3882640a3accf300c3175fcdd7572e77d6841'
BUNDLE_TREE_SHA256='a97bd7be8185379910a4e56e2d3e6da95ab5f9963eabdaa1facc1e925fecf685'
LINUX={'distribution':'Ubuntu-24.04','bubblewrap_path':'runtime/os-isolation/toolchain/extracted/usr/bin/bwrap',
    'bubblewrap_sha256':'e318903862396f96de3df57264e0158682b952fd3fb53ac23d876413e7b30f71',
    'linux_python_sha256':'e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f',
    'seccomp_library_sha256':'b4d9140a7797ccf3ac14f5d9d579b64f157111662940cb8330c632b11a8cea8e'}
PRELOAD_OLD=b'            import torch\n        except Exception as error:'
PRELOAD_NEW=b'''            import torch
            import torchvision
            import transformers
            from transformers import DINOv3ViTConfig, DINOv3ViTModel
            import torch._dynamo
            if (torchvision.__version__ != "0.24.1+cpu" or transformers.__version__ != "4.56.0"
                    or DINOv3ViTModel.__module__ != "transformers.models.dinov3_vit.modeling_dinov3_vit"
                    or any(not Path(p).resolve().is_relative_to(libraries[0]) for p in
                        (torchvision.__file__, transformers.__file__))):
                raise RuntimeError("isolation_reviewed_DINO_fixture_libraries_changed")
        except Exception as error:'''
PROBE_OLD=b'            "python_isolated": bool(sys.flags.isolated), "python_no_site": bool(sys.flags.no_site)})'
PROBE_NEW=b'''            "python_isolated": bool(sys.flags.isolated), "python_no_site": bool(sys.flags.no_site),
            "reviewed_DINO_fixture_libraries": {"torchvision": torchvision.__version__,
                "transformers": transformers.__version__, "DINOv3_model_module": DINOv3ViTModel.__module__,
                "preloaded_before_candidate_audit": True}})'''
FIT_WRAPPER=b'''
def fit(samples, output_dir, config):
    require(config == {'purpose': 'reviewed_DINO_FPN_FCOS_tiny_CPU_fixture_v1', '_readonly_assets': {}}, 'fixture_worker_config_changed')
    os.chdir(output_dir)
    return tiny_fixture_fit(samples, output_dir, {'purpose': 'reviewed_DINO_FPN_FCOS_tiny_CPU_fixture_v1'})
'''

def require(ok,code):
    if ok is not True:raise ValueError('dinov3_CPU_fixture_'+code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def pinned(pin):
    path=ROOT/pin[0]
    for node in (path,*path.parents):
        require(not node.is_symlink() and not (node.exists() and getattr(node.lstat(),'st_file_attributes',0)&0x400),'source_alias')
    raw=path.read_bytes();require(sha(raw)==pin[1],'source_changed');return raw

def derive_supervisor(raw):
    require(sha(raw)==BASE[1] and raw.count(PRELOAD_OLD)==1 and raw.count(PROBE_OLD)==1,'reviewed_supervisor_required')
    changed=raw.replace(PRELOAD_OLD,PRELOAD_NEW).replace(PROBE_OLD,PROBE_NEW)
    before=ast.parse(raw);after=ast.parse(changed);require(len(before.body)==len(after.body),'supervisor_structure_changed')
    names=[]
    for a,b in zip(before.body,after.body):
        if ast.dump(a,include_attributes=False)!=ast.dump(b,include_attributes=False):
            require(isinstance(a,ast.FunctionDef) and isinstance(b,ast.FunctionDef) and a.name==b.name=='_sandbox_worker','only_trusted_preload_derivative_allowed')
            names.append(a.name)
    require(names==['_sandbox_worker'],'one_trusted_preload_derivative_required');return changed

def stage_invocation(run,head):
    stage=run/'stage';source=stage/'source';(source/'src').mkdir(parents=True);(stage/'inputs').mkdir();output=run/'output';output.mkdir()
    algorithm=source/'src/algorithm.py';algorithm.write_bytes(head+FIT_WRAPPER)
    raw=b'explicit_tiny_CPU_fixture_not_a_real_photo';identity=sha(raw);image=stage/'inputs'/(identity+'.image');image.write_bytes(raw)
    hashes={'src/algorithm.py':sha(algorithm.read_bytes())};fingerprint=sha(canonical(hashes))
    request={'schema_version':1,'phase':'fit','device':'cpu','samples':[{'sample_id':identity,'image_ref':identity,'image_sha256':identity,
        'width':1,'height':1,'image_path':str(image),'is_defect':False,'boxes':[]}],
        'config':{'purpose':'reviewed_DINO_FPN_FCOS_tiny_CPU_fixture_v1'},'invocation_id':uuid4().hex}
    manifest={'schema_version':1,'source_root':str(source),'file_hashes':hashes,'candidate_fingerprint':fingerprint,'entrypoint':'src/algorithm.py',
        'output_dir':str(output),'stage_root':str(stage),'readonly_assets':[],'artifact':None,'isolation_scope':'external_os_isolation',
        'runtime_fingerprint':sha(canonical({'supervisor_base':BASE[1],'head':HEAD[1],'bundle':BUNDLE_MANIFEST_SHA256,
            'memory_limit_mb':4096,'timeout_seconds':120,'max_cpu_threads':4}))}
    executor=SimpleNamespace(runtime_root=run/'workers',execution_enabled=True,worker_module='mnc_harness.candidate_worker',max_cpu_threads=4,
        memory_limit_mb=4096,timeout_seconds=120,max_output_bytes=2*1024**2,last_receipt_path=None)
    return request,manifest,executor

def execute():
    require(os.name=='nt','Windows_parent_required')
    require(type(BUNDLE_MANIFEST_SHA256) is str and len(BUNDLE_MANIFEST_SHA256)==64
        and type(BUNDLE_TREE_SHA256) is str and len(BUNDLE_TREE_SHA256)==64,'completed_CPU_bundle_registration_required')
    base=pinned(BASE);worker=pinned(WORKER);head=pinned(HEAD);controls_raw=pinned(CONTROLS)
    require(sha((BUNDLE/'bundle.json').read_bytes())==BUNDLE_MANIFEST_SHA256,'bundle_manifest_changed')
    job=str(uuid4());run=ROOT/'runtime/os-isolation/dinov3-tiny-cpu-fixture-v1'/job;run.mkdir(parents=True,exist_ok=False)
    report_path=ROOT/'qa-output'/('dinov3-tiny-cpu-fixture-'+job+'.json');started=time.monotonic()
    report={'schema_version':1,'job_id':job,'state':'created','source_sha256':sha(Path(__file__).read_bytes()),'head_sha256':HEAD[1],
        'base_supervisor_sha256':BASE[1],'bundle_manifest_sha256':BUNDLE_MANIFEST_SHA256,'bundle_tree_sha256':BUNDLE_TREE_SHA256,
        'pretrained_or_real_TRAIN_DEV_used':False,'candidate_TRAIN_or_accuracy_qualified':False,'GPU_used':False,'cleanup_verified':None}
    outcome=None;executor=None
    try:
        controls=ModuleType('_fixed_DINO_CPU_fixture_controls');controls.__file__=str(ROOT/CONTROLS[0]);exec(compile(controls_raw,controls.__file__,'exec'),controls.__dict__)
        report['parent_controls']=controls.own_controls();require(controls.memory_available()>=8*1024**3,'host_memory_reserve')
        derivative=derive_supervisor(base);profile=run/'profile';profile.mkdir();script=profile/'os_isolation.py';script.write_bytes(derivative);(profile/'candidate_worker.py').write_bytes(worker)
        # This is fixed reviewed enforcement code, never candidate Python.
        name='mnc_harness._reviewed_dinov3_CPU_fixture_'+job.replace('-','_');module=ModuleType(name);module.__file__=str(script);module.__package__='mnc_harness';sys.modules[name]=module
        sys.path.insert(0,str(ROOT));exec(compile(derivative,str(script),'exec'),module.__dict__)
        bundle=module.LinuxMlBundle(BUNDLE,BUNDLE_MANIFEST_SHA256,BUNDLE_TREE_SHA256)
        provider=module.WslBubblewrapExecutor(distribution=LINUX['distribution'],bubblewrap_path=ROOT/LINUX['bubblewrap_path'],
            bubblewrap_sha256=LINUX['bubblewrap_sha256'],supervisor_sha256=sha(derivative),linux_python_sha256=LINUX['linux_python_sha256'],
            seccomp_library_sha256=LINUX['seccomp_library_sha256'],evidence_ref='qa-output/os-isolation-ml/summary.json',ml_bundle=bundle)
        request,manifest,executor=stage_invocation(run,head);report['state']='isolated_fixture_running';report['derived_supervisor_sha256']=sha(derivative)
        report_path.write_bytes(canonical(report));outcome=provider.execute(request,manifest,cpu_executor=executor)
        report.update(cleanup_verified=outcome.cleanup_verified,receipt_path=str(outcome.receipt_path),result_ok=outcome.result.get('ok'),worker_error_code=outcome.result.get('error_code'))
        require(outcome.cleanup_verified is True and outcome.result.get('ok') is True,'actual_fixture_or_cleanup_failed')
        receipt=json.loads(outcome.receipt_path.read_bytes());proof=receipt['linux_evidence'];probe=proof['ml_runtime_probe']
        require(probe['reviewed_DINO_fixture_libraries']=={'torchvision':'0.24.1+cpu','transformers':'4.56.0',
            'DINOv3_model_module':'transformers.models.dinov3_vit.modeling_dinov3_vit','preloaded_before_candidate_audit':True},'trusted_preload_evidence_required')
        metrics_path=run/'output/tiny-metrics.json';require(metrics_path.stat().st_size<32*1024,'bounded_metrics_required');metrics=json.loads(metrics_path.read_bytes())
        require(metrics['optimizer_steps']==2 and metrics['head_before']!=metrics['head_after'] and metrics['saved_and_weights_only_reloaded'] is True
            and metrics['reload_predictions_identical'] is True and metrics['backbone_gradients_absent'] is True
            and metrics['CPU_only'] is True and metrics['CUDA_initialized'] is False,'actual_two_step_head_and_reload_required')
        report.update(state='actual_tiny_CPU_head_fixture_and_cleanup_verified',metrics={'path':str(metrics_path),'sha256':sha(metrics_path.read_bytes())},
            optimizer_steps=2,pretrained_used=False,remaining_namespace_processes=proof['remaining_namespace_processes'],remaining_processes=proof['remaining_processes'])
    except BaseException as error:
        report.update(state='tiny_CPU_fixture_failed',error_type=type(error).__name__,error_code=str(error)[:160] if type(error) is ValueError else getattr(error,'code',None))
        if getattr(error,'receipt_path',None):report['receipt_path']=str(error.receipt_path);report['cleanup_verified']=getattr(error,'cleanup_verified',None)
        if isinstance(error,(KeyboardInterrupt,SystemExit)):raise
    finally:
        report['elapsed_wall_seconds']=time.monotonic()-started;report_path.write_bytes(canonical(report))
        print(json.dumps({'report':str(report_path),'sha256':sha(report_path.read_bytes()),'state':report['state'],'cleanup_verified':report['cleanup_verified']}),flush=True)
    return 0 if report['state']=='actual_tiny_CPU_head_fixture_and_cleanup_verified' else 1

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_or_fixture_executed':False}));return 0
    return execute()
if __name__=='__main__':raise SystemExit(main())
