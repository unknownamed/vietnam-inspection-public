"""Unarmed partial78 screening; fullstate CPU qualification precedes prediction.

Official27GB weight hashes are reused through the reviewed schema2 retained-FD
mechanism. The exact qualified partial checkpoint supplies only its FP32 head.
"""
from __future__ import annotations
import ast,hashlib,json,sys
from pathlib import Path,PurePosixPath
from types import ModuleType

BASE=('tools/lab-dinov3-comparison-v1.py','92da3cf026deb901397cec04386eca5cc69c1dedb802f7654b88299a26eac4f5')
IDENTITY=('mnc_harness/dinov3_7b_train_assets_v2.py','bdb100503549d282eff8ef82ed8283b7d54e46cbf595191e37a3f3e82a969148')
SCOPE='dinov3_7B_partial78_readonly_DEV_screen32_v2';CANDIDATE='dinov3-7b-lvd-boxhead-v1'
RUN='00000000-0000-4000-8000-aef4a21cff09';_NAMESPACE=None
FULLSTATE={
 'partial-state.py':('dinov3_7b_train_state_v1.py','84c6d114ee2e9a246d5d5050a6b83d059fe3eeab46d50e38724e87d03be19af6'),
 'partial-contract.py':('dinov3_7b_train_contract_v1.py','3030b92924a3217874f1e53289f60902d1300027b5a2c127685b54553ff8332e'),
 'partial-typed.py':('dfine_checkpoint_migration.py','dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de'),
 'partial-training.py':('dfine_training.py','410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'),
 'partial-transport.py':('adapters/dfine_worker_v5.py','a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e')}
INSPECT=('tools/lab-dinov3-L-checkpoint483-audit-v1.py','0fbb7042bb19c180819e87294fe15735b52ab6d9b34b5d89a6aad991e35c06e9')
EXPECTED_PROGRESS={'optimizer_steps':78,'tile_forwards':624,'next_cursor':{'epoch':0,'index':624},'complete':False}
LINEAGE={'worker_source_sha256':'83f14870a790d6da2a52bfd8c753c1ef8fb61eead5ebeadda0f364f8f40c3bde',
         'guard_source_sha256':'722cec56108de0bbdd84777847e3a5a63bcba523f5fc419fa15e0e32472473f1'}

def configure_quiet_timing(protocol):
    n=namespace();n.require(protocol.PURPOSE=='selected_gpu_cuda_drained_quiet_window_v2' and protocol.QUIET_SECONDS==2.1
        and protocol.SAMPLE_GAP_SECONDS==.5 and protocol.BURST_SECONDS==4. and protocol.BOUNDARY_GRACE_SECONDS==3.
        and (protocol.SETTLE_SECONDS,protocol.RELEASE_WAIT_SECONDS) in ((1.1,5.),(2.6,7.)),'exact_existing_timing_basis_required')
    protocol.SETTLE_SECONDS=2.6;protocol.RELEASE_WAIT_SECONDS=7.


def load_intermediate_head(torch,model,h,head,registration,pacer):
    n=namespace();cwd=Path.cwd();package=Path(head.__file__).parent
    pacer.boundary('cpu_maintenance',force=True)
    for source,(relative,pin) in FULLSTATE.items():
        path=package/relative
        if not path.parent.exists():path.parent.mkdir(mode=0o700)
        n.private(path.parent,directory=True)
        with path.open('xb') as f:__import__('os').chmod(path,0o600);f.write(n.read(cwd/source,512*1024,pin))
    from mnc_harness import dinov3_7b_train_state_v1 as state,dinov3_7b_train_contract_v1 as contract,dfine_checkpoint_migration as typed
    n.require(all(n.sha(Path(module.__file__).read_bytes())==pin for module,pin in (
        (state,FULLSTATE['partial-state.py'][1]),(contract,FULLSTATE['partial-contract.py'][1]),(typed,FULLSTATE['partial-typed.py'][1]))),'fixed_fullstate_sources_required')
    torch.serialization.clear_safe_globals();n.require(torch.serialization.get_safe_globals()==[],'empty_safe_globals_required')
    plan=registration['phase_plan'];transport=state.transport_namespace(package/'adapters/dfine_worker_v5.py',plan,contract)
    store=state.PhaseStore(Path(h['path']).parent.parent,transport,h['checkpoint_binding'],head.digest(head.SETTINGS),plan,contract,torch,typed,head,
        monitor=lambda:pacer.boundary('cpu_maintenance'))
    selected=store.selected(expected_pointer_sha256=h['pointer_sha256']);n.require(selected['sha256']==h['sha256'] and selected['bytes']==138773451,'exact_publication78_payload_required')
    saved,progress=store.read(selected);n.require(progress==EXPECTED_PROGRESS and selected['receipt']['updates']==78
        and selected['receipt']['committed_exposures']==624 and selected['receipt']['cursor']=={'epoch':0,'index':624},'fullstate78_progress_required')
    inspector=n.module(cwd/'fixed-CPU-inspector.py',INSPECT[1],'_partial78_CPU_state_inspector');inspection=inspector.validate_cpu_state(torch,saved)
    n.require(inspection['Python_and_Torch_CPU_RNG_payloads_validated'] is True
        and inspection['CUDA_RNG_restored_or_tested'] is False,'existing_AdamW_and_CPU_RNG_validator_required')
    e=saved['evidence'];n.require(saved['candidate_id']==model._dinov3_candidate_id==CANDIDATE and saved['backbone_sha256']==h['backbone_sha256']
        and saved['held_out_fold'] is None and saved['gradients_pending'] is False and e.get('fit_complete',False) is False,'partial78_not_completed_fit_required')
    fingerprint=head.state_fingerprint(saved['head']);pacer.boundary('initializing',force=True);head._load_head_state(model,saved['head'])
    n.require(head.state_fingerprint(head.head_state(model))==fingerprint,'loaded_partial_head_changed')
    proof={'purpose':'partial78_weights_only_CPU_fullstate_qualified_for_inference_only','progress':progress,
        'payload_sha256':h['sha256'],'pointer_sha256':h['pointer_sha256'],'all_saved_state_fingerprint':saved['state_fingerprint'],
        'inspection':inspection,'optimizer_steps_performed':0,'optimizer_or_RNG_restored':False,'CUDA_training_resume_qualified':False,
        'original_failed_TRAIN_attempt_reclassified':False,'uncommitted_tail_forward_count':5,
        'training_exposure_evidence':{k:e[k] for k in ('tile_forwards','positive_target_forwards','positive_bbox_rows',
            'positive_nonzero_regression_backward_microbatches','optimizer_steps_with_positive_nonzero_regression','class_exposure_counts') if k in e}}
    return {'head_fingerprint':fingerprint,'checkpoint_sha256':h['sha256'],'training_evidence':dict(e,fit_complete=False),
        'optimizer_or_RNG_restored':False,'partial_state_qualification':proof}


def validate_approval(spec,*,guard,monitor=None):
    n=namespace();cwd=Path(spec.cwd);expected=guard.EVALUATION_REGISTRATION_SHA256;pins=dict(spec.command.readonly_file_pins)
    n.require(n.pin(expected) and pins.get(str(cwd/'evaluation-registration.json'))==expected and spec.command.training_scope==SCOPE,'explicit_screening_registration_required')
    r=json.loads(n.read(cwd/'evaluation-registration.json',1024**2,expected));h=r['heads']['final'];binding=h['checkpoint_binding']
    n.require(r['candidate_id']==guard.EVALUATION_CANDIDATE_ID==CANDIDATE and r['training_run_id']==RUN and r['DEV_used_in_training'] is False
        and r['actual_TRAIN_partial_checkpoint_qualified'] is False and r['fullstate_inference_qualification_required'] is True and r['four_actual_completed_phase_heads_qualified'] is False
        and r['selected_optimizer_steps']==78 and r['selected_tile_forwards']==624 and n.pin(r['source_failed_TRAIN_qualification_sha256'])
        and r['weight_verification_mode']=='prior_CPU_full_SHA_plus_actual_TRAIN_and_fresh_nine_retained_FD_identities_v2'
        and r['asset_identity']['schema_version']==2 and r['asset_identity']['source_CPU_full_SHA_verified'] is True
        and r['asset_identity']['new_full_weight_SHA_performed'] is False and n.pin(h['sha256']) and n.pin(h['pointer_sha256'])
        and h['backbone_sha256']==n.CANDIDATES[CANDIDATE]['backbone'] and binding['run_id']==RUN and binding['phase']=='final'
        and all(binding[k]==v for k,v in LINEAGE.items()) and h['head_fingerprint'] is None
        and PurePosixPath(h['path']).parent==PurePosixPath('/tmp/mnc-harness-1015/dinov3-7b-train-v1')/RUN/'final/checkpoints'
        and len(r['inputs']['final'])==32 and set(r['heads'])==set(r['inputs'])=={'final'},'exact_selected78_and32_inputs_required')
    approval=json.loads(n.read(cwd/'training-approval.json',65536,spec.command.training_approval_pin[1]))
    n.require(set(approval)=={'schema_version','purpose','training_run_id','chunk_index','request_sha256'} and approval['schema_version']==1
        and approval['purpose']==SCOPE and approval['training_run_id']==r['evaluation_run_id'],'screening_approval_required')
    request=json.loads(n.read(cwd/'prediction-request.json',128*1024,approval['request_sha256']));n.validate_request(request,r)
    n.require(request['phase']=='final' and request['job_id']==spec.job_id and request['batch_index']==approval['chunk_index']
        and request['registration_sha256']==expected and request['batch_index'] in (0,1)
        and r['fixed_batches']==[sorted(r['inputs']['final'])[:16],sorted(r['inputs']['final'])[16:]]
        and [s['sample_id'] for s in request['samples']]==r['fixed_batches'][request['batch_index']]
        and r['protected_job_wall_seconds']==2700 and r['worker_wall_seconds']==2400 and r['total_protected_wall_seconds']==5400
        and r['automatic_failure_retry'] is False,'exact_two_fixed16_screening_jobs_required')
    if monitor is not None and (cwd/'prediction-index.json').exists():n.postexit(spec,request,r,guard,monitor)
    return approval

def namespace():
    global _NAMESPACE
    if _NAMESPACE is not None:return _NAMESPACE
    here=Path(__file__).absolute();path=here.with_name('comparison-worker-basis.py')
    if not path.exists():path=here.parents[1]/BASE[0]
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE[1]:raise ValueError('DINO_7B_screen_worker_basis_changed')
    m=ModuleType('_fixed_7B_screen_worker');m.__file__=str(path);sys.modules[m.__name__]=m;exec(compile(raw,str(path),'exec'),m.__dict__)
    m.SCOPE=SCOPE;m.IDENTITY_SHA=IDENTITY[1];m.validate_approval=validate_approval;m.load_intermediate_head=load_intermediate_head
    m.CANDIDATES[CANDIDATE]['compute']=2400;_NAMESPACE=m
    fn=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='run_entrypoint');sites={'load':0,'fingerprint':0,'complete':0,'capture':0,'index':0,'atomic':0}
    for node in ast.walk(fn):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and isinstance(node.func.value,ast.Name) and node.func.value.id=='head' and node.func.attr=='load_head':
            node.func=ast.Name(id='load_intermediate_head',ctx=ast.Load());node.args=[ast.Name(id=k,ctx=ast.Load()) for k in ('torch','model','h','head','registration','pacer')];node.keywords=[];sites['load']+=1
        if isinstance(node,ast.Compare) and ast.unparse(node.left)=="loaded['head_fingerprint']":
            node.left=ast.parse("loaded['checkpoint_sha256']",mode='eval').body;node.comparators=[ast.parse("h['sha256']",mode='eval').body];sites['fingerprint']+=1
        if isinstance(node,ast.Compare) and ast.unparse(node.left)=="loaded['training_evidence']['fit_complete']":node.comparators=[ast.Constant(value=False)];sites['complete']+=1
        if isinstance(node,ast.With):
            for i,statement in list(enumerate(node.body)):
                if isinstance(statement,ast.Delete) and [ast.unparse(v) for v in statement.targets]==['model','encoder','loaded']:
                    node.body[i:i]=ast.parse("partial_head_fingerprint=loaded['head_fingerprint'];partial_state_qualification=loaded['partial_state_qualification']").body;sites['capture']+=1
        if isinstance(node,ast.Dict) and any(isinstance(k,ast.Constant) and k.value=='inference_tile_forwards' for k in node.keys):
            node.keys.extend([ast.Constant(value='partial_head_fingerprint'),ast.Constant(value='partial_state_qualification')]);node.values.extend([ast.Name(id='partial_head_fingerprint',ctx=ast.Load()),ast.Name(id='partial_state_qualification',ctx=ast.Load())]);sites['index']+=1
    writer=next(v for v in fn.body if isinstance(v,ast.FunctionDef) and v.name=='write_once')
    for node in ast.walk(writer):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='immutable' and [ast.unparse(v) for v in node.args]==['cwd / name','value']:
            node.func=ast.Attribute(value=ast.Name(id='guard',ctx=ast.Load()),attr='_quiescence_write_once',ctx=ast.Load());node.args=[ast.Name(id=v,ctx=ast.Load()) for v in ('spec','name','value')];node.keywords=[ast.keyword(arg='producer',value=ast.Constant(value='worker'))];sites['atomic']+=1
    if sites!={'load':1,'fingerprint':1,'complete':1,'capture':1,'index':1,'atomic':1}:raise ValueError('DINO_7B_screen_exact_five_partial_sites_required')
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(here),'exec'),m.__dict__);return m

def __getattr__(name):
    if name.startswith('__'):raise AttributeError(name)
    return getattr(namespace(),name)
