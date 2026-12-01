"""Opt-in synthetic CPU resume proof in the unchanged verified OS boundary.

Default inert. Reuses the completed CPU wheel tree and the exact prior trusted
supervisor derivative. No pretrained weights, real TRAIN/DEV, LAB, or GPU.
"""
from __future__ import annotations
import argparse,hashlib,json,math,os,re,sys,time
from pathlib import Path
from types import ModuleType
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
BASE=('tools/run-dinov3-tiny-head-fixture.py','69cabbc6cb0d3848b96282f5ef4244f1a89e3147432fba3aa92ea894be68b95c')
FIXTURE=('mnc_harness/dinov3_tiny_resume_fixture_v1.py','ac1811859e7783ae481d47882e9ebbe29e287873373f98e6604e3cd671c5584b')
PACKAGE=('mnc_harness/__init__.py','77372cdb1edaaf7e62ef46d5878ae7679b3c2362545fb6309cb6abc71c9ce520')
TYPED=('mnc_harness/dfine_checkpoint_migration.py','dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de')
DERIVED_SHA='857d337550e83b4abfa00eddd6efbcd8eb8ea32fb8b60865d5e8ee8b148879e3'
PURPOSE='reviewed_DINO_FPN_FCOS_tiny_CPU_resume_fixture_v1'
AREA=ROOT/'runtime/os-isolation/dinov3-tiny-resume-fixture-v1'
TIMEOUT=180

def require(ok,code):
    if ok is not True:raise ValueError('DINO_CPU_resume_'+code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def invocation_bytes(value):return json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
def load_base():
    path=ROOT/BASE[0]
    for node in (path,*path.parents):
        require(not node.is_symlink() and not (node.exists() and getattr(node.lstat(),'st_file_attributes',0)&0x400),'source_alias')
    raw=path.read_bytes();require(sha(raw)==BASE[1],'fixed_prior_launcher_changed')
    module=ModuleType('_fixed_DINO_CPU_resume_boundary');module.__file__=str(path)
    exec(compile(raw,str(path),'exec'),module.__dict__);return module

def prepare():
    base=load_base();sources={BASE[0]:BASE[1]}
    staged={'src/algorithm.py':base.pinned(FIXTURE),'src/mnc_harness/__init__.py':base.pinned(PACKAGE),
        'src/mnc_harness/dinov3_detection_candidate.py':base.pinned(base.HEAD),
        'src/mnc_harness/dfine_checkpoint_migration.py':base.pinned(TYPED)}
    for pin in (FIXTURE,PACKAGE,base.HEAD,TYPED,base.BASE,base.WORKER,base.CONTROLS):sources[pin[0]]=pin[1]
    derivative=base.derive_supervisor(base.pinned(base.BASE));require(sha(derivative)==DERIVED_SHA,'exact_verified_boundary_derivative_required')
    # Only registration metadata is read here. The unchanged provider verifies
    # the complete read-only library tree before and after actual execution.
    require(sha((base.BUNDLE/'bundle.json').read_bytes())==base.BUNDLE_MANIFEST_SHA256,'bundle_registration_changed')
    return base,staged,derivative,sources

def stage_invocation(base,run,staged):
    # Reuse the fixed request schema and sentinel; replace only the source set
    # and fixture purpose, never the enforcement worker or its audit policy.
    request,manifest,executor=base.stage_invocation(run,b'')
    source=Path(manifest['source_root'])
    for name,raw in staged.items():
        path=source/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    hashes={name:sha(raw) for name,raw in staged.items()};manifest['file_hashes']=hashes
    manifest['candidate_fingerprint']=sha(canonical(hashes));request['config']={'purpose':PURPOSE}
    manifest['runtime_fingerprint']=sha(canonical({'supervisor':DERIVED_SHA,'sources':hashes,'bundle':base.BUNDLE_MANIFEST_SHA256,
        'memory_limit_mb':4096,'timeout_seconds':TIMEOUT,'max_cpu_threads':4}))
    executor.timeout_seconds=TIMEOUT
    return request,manifest,executor

def metrics_valid(value):
    require(type(value) is dict and value.get('purpose')=='actual_synthetic_tiny_CPU_resume_next_update_equivalence_v1'
        and value.get('fixture_id')=='fixture_only_not_L_or_7B_resume_v1'
        and value.get('fixed_head_sha256')=='8d7a48e061d75e82e7f438d5bc8f6e259b545cc1e97ed1a132e8e31365d5cf62'
        and value.get('typed_utility_sha256')==TYPED[1],'actual_fixed_restore_source_required')
    for name in ('saved_and_weights_only_reloaded','actual_fixed_restore_called','head_optimizer_Python_Torch_RNG_and_cursor_exact',
        'next_update_exact','backbone_gradients_absent','CPU_only'):require(value.get(name) is True,'actual_resume_evidence_required')
    for name in ('CUDA_initialized','pretrained_weights_used','L_7B_runtime_memory_or_accuracy_qualified','OS_cleanup_qualified_by_this_function'):
        require(value.get(name) is False,'synthetic_CPU_scope_changed')
    require(type(value.get('real_TRAIN_or_DEV_images')) is int and value['real_TRAIN_or_DEV_images']==0
        and type(value.get('actual_optimizer_calls')) is int and value['actual_optimizer_calls']==3
        and type(value.get('actual_forward_backward_microbatches')) is int and value['actual_forward_backward_microbatches']==24
        and value.get('resume_cursor')=={'epoch':0,'visit_index':8} and value.get('next_cursor')=={'epoch':1,'visit_index':0},'exact_actual_update_counts_required')
    require(value.get('captured_state_fingerprint')==value.get('restored_state_fingerprint')
        and value.get('uninterrupted_next_state_fingerprint')==value.get('restored_next_state_fingerprint')
        and type(value.get('captured_state_fingerprint')) is dict and type(value.get('restored_next_state_fingerprint')) is dict
        and value.get('head_initial')!=value.get('head_after'),'exact_next_update_and_changed_head_required')
    for name in ('captured_state_fingerprint','restored_next_state_fingerprint'):
        fp=value[name];require(fp.get('algorithm')=='typed_containers_and_exact_cpu_tensor_bytes_sha256_v1'
            and type(fp.get('sha256')) is str and re.fullmatch('[0-9a-f]{64}',fp['sha256']) is not None
            and all(type(fp.get(k)) is int and fp[k]>0 for k in ('tensor_count','tensor_bytes','container_count','scalar_count')),
            'actual_typed_tensor_fingerprint_required')
    for update in ('first_update','next_update'):
        row=value.get(update) or {};micro=row.get('microbatches')
        require(type(micro) is list and len(micro)==8 and sum(v.get('positive') is True for v in micro)==4
            and type(row.get('gradient_norm_before_clip')) in (int,float) and math.isfinite(row['gradient_norm_before_clip'])
            and row['gradient_norm_before_clip']>0,'positive_actual_accumulation_required')
        for microbatch in micro:
            losses=microbatch.get('losses') or {}
            require(set(losses)=={'classification','bbox_regression','bbox_ctrness'}
                and all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in losses.values())
                and (microbatch['positive'] is False or losses['bbox_regression']>0 and losses['bbox_ctrness']>0),
                'actual_finite_positive_box_supervision_required')
    return value

def validate_output(base,run,manifest,executor,outcome,source_pins):
    require(outcome.cleanup_verified is True and outcome.result.get('ok') is True,'actual_fixture_and_cleanup_required')
    receipt=json.loads(outcome.receipt_path.read_bytes());proof=receipt['linux_evidence']
    require(receipt['state']=='succeeded' and receipt['error_code'] is None and proof['exit_code']==0
        and proof['remaining_processes']==proof['remaining_namespace_processes']==0
        and all(v is True for v in proof['native_boundary_probe'].values()),'actual_native_boundary_required')
    probe=proof['ml_runtime_probe'];require(probe['torch']=='2.9.1+cpu' and probe['python_isolated'] is True and probe['python_no_site'] is True
        and probe['reviewed_DINO_fixture_libraries']=={'torchvision':'0.24.1+cpu','transformers':'4.56.0',
        'DINOv3_model_module':'transformers.models.dinov3_vit.modeling_dinov3_vit','preloaded_before_candidate_audit':True},'pinned_trusted_preload_required')
    output=run/'output';path=output/'tiny-resume-metrics.json';require(0<path.stat().st_size<64*1024,'bounded_metrics_required')
    metrics=metrics_valid(json.loads(path.read_bytes()));checkpoint=output/'tiny-resume.pth'
    require(0<checkpoint.stat().st_size<=128*1024**2 and sha(checkpoint.read_bytes())==metrics['checkpoint_sha256'],'saved_full_resume_bytes_required')
    expected={'checkpoint':{'path':checkpoint.name,'sha256':metrics['checkpoint_sha256']},
        'fit_metrics':{'path':path.name,'sha256':sha(path.read_bytes())}}
    output_manifest=json.loads((output/'output-manifest.json').read_bytes())
    require(output_manifest['phase']=='fit' and output_manifest['files']==expected
        and output_manifest['candidate_fingerprint']==manifest['candidate_fingerprint']
        and output_manifest['runtime_fingerprint']==manifest['runtime_fingerprint']
        and {p.name for p in output.iterdir()}=={'tiny-resume.pth','tiny-resume-metrics.json','output-manifest.json'},'only_registered_outputs_required')
    for name,pin in source_pins.items():base.pinned((name,pin))
    return {'metrics_path':str(path),'metrics_sha256':sha(path.read_bytes()),'checkpoint_sha256':metrics['checkpoint_sha256'],
        'checkpoint_bytes':checkpoint.stat().st_size,'actual_optimizer_calls':3,'actual_forward_backward_microbatches':24,
        'head_optimizer_Python_Torch_RNG_and_cursor_exact':True,'next_update_exact':True}

def execute():
    require(os.name=='nt','Windows_parent_required');base,staged,derivative,sources=prepare()
    AREA.mkdir(parents=True,exist_ok=True)
    for node in (AREA,*AREA.parents):require(not node.is_symlink() and not (getattr(node.lstat(),'st_file_attributes',0)&0x400),'run_directory_alias')
    # Persistent single attempt: a failed or completed qualification is retained,
    # and another run needs a reviewed new profile rather than an implicit retry.
    job=str(uuid4());intent=AREA/'attempt.json'
    with intent.open('xb') as stream:stream.write(canonical({'job_id':job,'source_sha256':sha(Path(__file__).read_bytes()),'source_pins':sources}))
    run=AREA/job;run.mkdir();report_path=ROOT/'qa-output'/('dinov3-tiny-resume-fixture-'+job+'.json');started=time.monotonic()
    report={'schema_version':1,'job_id':job,'state':'created','source_sha256':sha(Path(__file__).read_bytes()),'source_pins':sources,
        'derived_supervisor_sha256':DERIVED_SHA,'pretrained_or_real_TRAIN_DEV_used':False,'LAB_accessed':False,'GPU_used':False,
        'candidate_TRAIN_or_accuracy_qualified':False,'cleanup_verified':None,
        'bundle_manifest_sha256':base.BUNDLE_MANIFEST_SHA256,'bundle_tree_sha256':base.BUNDLE_TREE_SHA256,
        'limits':{'CPU_cores':4,'memory_limit_mb':4096,'timeout_seconds':TIMEOUT,'host_memory_reserve_bytes':8*1024**3}}
    try:
        controls=ModuleType('_fixed_DINO_CPU_resume_controls');controls.__file__=str(ROOT/base.CONTROLS[0])
        exec(compile(base.pinned(base.CONTROLS),controls.__file__,'exec'),controls.__dict__)
        report['parent_controls']=controls.own_controls();require(controls.memory_available()>=8*1024**3,'host_memory_reserve')
        profile=run/'profile';profile.mkdir();script=profile/'os_isolation.py';script.write_bytes(derivative)
        (profile/'candidate_worker.py').write_bytes(base.pinned(base.WORKER))
        name='mnc_harness._reviewed_dinov3_CPU_resume_'+job.replace('-','_');module=ModuleType(name)
        module.__file__=str(script);module.__package__='mnc_harness';sys.modules[name]=module
        if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
        exec(compile(derivative,str(script),'exec'),module.__dict__)
        bundle=module.LinuxMlBundle(base.BUNDLE,base.BUNDLE_MANIFEST_SHA256,base.BUNDLE_TREE_SHA256)
        provider=module.WslBubblewrapExecutor(distribution=base.LINUX['distribution'],bubblewrap_path=ROOT/base.LINUX['bubblewrap_path'],
            bubblewrap_sha256=base.LINUX['bubblewrap_sha256'],supervisor_sha256=DERIVED_SHA,linux_python_sha256=base.LINUX['linux_python_sha256'],
            seccomp_library_sha256=base.LINUX['seccomp_library_sha256'],evidence_ref='qa-output/os-isolation-ml/summary.json',ml_bundle=bundle)
        request,manifest,executor=stage_invocation(base,run,staged)
        request_sha=sha(invocation_bytes(request));manifest_sha=sha(invocation_bytes(manifest))
        report.update(state='isolated_CPU_resume_running',request_sha256=request_sha,manifest_sha256=manifest_sha);report_path.write_bytes(canonical(report))
        outcome=provider.execute(request,manifest,cpu_executor=executor)
        report.update(cleanup_verified=outcome.cleanup_verified,receipt_path=str(outcome.receipt_path),result_ok=outcome.result.get('ok'),worker_error_code=outcome.result.get('error_code'))
        require(provider.verify_cleanup_receipt(outcome.receipt_path,request_sha256=request_sha,manifest_sha256=manifest_sha,cpu_executor=executor) is True,
            'unchanged_frozen_cleanup_validator_required')
        report['evidence']=validate_output(base,run,manifest,executor,outcome,sources)
        report.update(state='actual_tiny_CPU_OS_resume_next_update_and_cleanup_verified',remaining_processes=0,remaining_namespace_processes=0)
    except BaseException as error:
        report.update(state='tiny_CPU_resume_fixture_failed',error_type=type(error).__name__,error_code=str(error)[:160] if type(error) is ValueError else getattr(error,'code',None))
        if getattr(error,'receipt_path',None):report.update(receipt_path=str(error.receipt_path),cleanup_verified=getattr(error,'cleanup_verified',None))
        if isinstance(error,(KeyboardInterrupt,SystemExit)):raise
    finally:
        report['elapsed_wall_seconds']=time.monotonic()-started;report_path.write_bytes(canonical(report))
        print(json.dumps({'report':str(report_path),'sha256':sha(report_path.read_bytes()),'state':report['state'],'cleanup_verified':report['cleanup_verified']}),flush=True)
    return 0 if report['state']=='actual_tiny_CPU_OS_resume_next_update_and_cleanup_verified' else 1

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_or_fixture_executed':False}));return 0
    return execute()
if __name__=='__main__':raise SystemExit(main())
