"""Windows650 -> independent LAB generation; state equality, no TRAIN grant.

Only binding.runtime_pins_fingerprint changes. Preserving saved bytes does
not imply bit-identical future cp312 Windows / cp310 Linux CUDA operations.
"""
from copy import deepcopy
from dataclasses import asdict
import base64,hashlib,json,math,re,sys
from pathlib import Path,PurePosixPath
from types import ModuleType
from uuid import UUID

PROJECT=Path(__file__).resolve().parents[1]
ROOT='/tmp/mnc-harness-1015'
RUN='00000000-0000-4000-8000-9b15371571e9'
IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
RECOVERY_PARENT=('tools/run-dfine-windows-checkpoint-recovery-v1.py','9502df3fee1dcd7fd95561823fc02299827d430bee2ec1f382cc57bdfedc2e1c')
RECOVERY_REPORT=('qa-output/dfine-windows-checkpoint-recovery-v1/00000000-0000-4000-8000-ce3b41126e59-recovery.json','9f67445fa5e7225b0beec82fd427262fee7593f936c830e28a687b90ab6bc3cb')
ROOT_PROOF=('qa-output/dfine-windows-checkpoint-recovery-v1/00000000-0000-4000-8000-ce3b41126e59-root-closed-validation.json','8a024e6d28a36bc25e00a5cd78c8231641964b4b061fdba65b7c9d5926b8bb30')
REFERENCE=('mnc_harness/dfine_checkpoint_migration.py','dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de')
REFERENCE_HELPER=('tools/migrate-dfine-training-checkpoint.py','255b7569218f9b7b5f58443d445152fa178e25fb76f5d8b72941c62a09aab0c8')
INSPECTOR=('tools/inspect-dfine-training-checkpoint-v3.py','ce24df21eb16904ef9655533837093c88d2d1c9e922fa18d3cc0eac2906f62d7')
PRIMITIVES=('tools/finalize-lab-runtime-permissions.py','26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a')
CPU_GUARD=('mnc_harness/lab_owned_worker_reap_guard.py','3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0')
CUDA_PARENT=('tools/run-lab-cuda-smoke.py','b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1')
BACKEND_OWNER=('mnc_harness/dfine_backend_owner.py','8130fbd879eacc00d6491986e02c03b4dfd600ce20b350f40c6daf5e0db012a1')
CPU450_REPORT=('qa-output/dfine-observability-generation/00000000-0000-4000-8000-2f522fcf6d72.json','6b104154778985296e25a136e03be98203ba494893d2a2cb7d0745a67753304c')
LAB_TRAIN_REPORT=('qa-output/dfine-lab-training-v3/00000000-0000-4000-8000-45db37dc376a.json','99ff0db69c61c0c59c5e00cf88fe346eafa762972a8f24b450fa3a2dd8753bd9')
LAB_LEDGER='qa-output/dfine-lab-training-v3/runs/'+IDENTITY+'/run.json'
LAB_LEDGER_SHA='08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12'
WINDOWS_LEDGER='runtime/dfine-windows-training-v2/run.json'
WINDOWS_LEDGER_SHA='a020958c0a9ccbc1c072ab1af00f702962a0459ee945678927e552e707e53ba9'
SOURCE_SHA='45d6b9a8ef6c08f55dbdfb0ce92b3a0b6ba5cc5c46783a829180f6cff463edfb'
SOURCE_BYTES=751602840
PROGRESS={'updates':650,'committed_exposures':10300,'cursor':{'epoch':10,'index':320}}
SETTINGS_SHA='3d3cb8644798ebaa25d3a0905faaa26ca22cefecd6ad03b8b93fe9182d5399dc'
A5_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
GEOMETRY_SHA='410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
ASSETS=ROOT+'/assets/dfine-transaction-v6'
RUNTIME_ROOT=ROOT+'/environments/cuda-cp310-v1'
RUNTIME_REGISTRATION_SHA='c5c1875a9a27fee5f12760082221eba63804c4b88fccc8b20b14e92772bc9e6a'
TARGET_INPUTS={'train_manifest':{'path':ROOT+'/assets/dfine-train-seed42-v2/train/train-manifest.json',
    'sha256':'5447c0f48f01ac66397cb06fb89107bfeb71ab364e56f2051e15522dac79990c'},
    'settings':{'path':ROOT+'/assets/dfine-train-seed42-v2/settings.json','sha256':SETTINGS_SHA}}
TRANSACTION_PINS=[
    [ASSETS+'/code/mnc_harness/__init__.py','77372cdb1edaaf7e62ef46d5878ae7679b3c2362545fb6309cb6abc71c9ce520'],
    [ASSETS+'/code/mnc_harness/adapters/__init__.py','376e35761aea5a0b755d92ea959abb06afa609341ecafccf0d2e7325a122306c'],
    [ASSETS+'/code/mnc_harness/adapters/dfine_worker.py',A5_SHA],[ASSETS+'/code/mnc_harness/dfine_training.py',GEOMETRY_SHA],
    [ASSETS+'/assets.v6.json','3af4aa8729d8d915492fca9bbf30cd3a75f2dd653ca96b1d88c7b62145883d11']]
PRECISION={'precision_policy':'full_fp32_model_loss_backward_v1','runtime_precision_override':True,
    'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,'scaler_enabled':False,
    'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.0}
PRESERVED={'schema_version','purpose','settings','model','optimizer','scaler','cursor','updates','committed_exposures',
    'python_rng','torch_rng','cuda_rng','gradients_pending'}|set(PRECISION)
PURPOSE='windows650_to_lab_same_run_binding_migration_v1'
STATE='lab_return_checkpoint_cpu_state_equal'
LIMIT=2*1024**3
KNOWN_V7_FAILURE={
    'activation':('tools/run-dfine-windows-training-activated-v7.py','ce3729f91c59af28699f2754196b6fc7b83c2d8594ddcf3aaae543e9c9cadd85'),
    'history':('qa-output/dfine-windows-training-v7/closed-seven-row-failed-ledger.json','0fbaa3ad64857669ba03ca0a7c7f8110765305dc5bccf0214c04cb5a13b6058c'),
    'attempt':('qa-output/dfine-windows-training-v7/00000000-0000-4000-8000-364913b18c1b-attempt.json','d2584e315913b67e3bc2281ae880f1a8f105f3a8a7378350cb0cf540be36948b'),
    'stage':('qa-output/dfine-windows-training-v7/00000000-0000-4000-8000-b32f9adf934b.json','f2cee8b27e579428a730c6a50c633c7545404598eb7aacf1d49c0baa530668cb'),
    'root_RCA':('qa-output/dfine-windows-training-v7/00000000-0000-4000-8000-364913b18c1b-root-startup-gap-RCA.json','645dc6cc1d5d182f3620160888578c60b0f70fe76539d38fabe743258609e533')}


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(value):return digest(canonical(value))
def sha(value):return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None
def require(ok,code):
    if ok is not True:raise ValueError('lab_return_migration_'+code)
def parse(raw):
    def pairs(rows):
        result={}
        for k,v in rows:
            require(k not in result,'duplicate_json_key');result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:require(False,'finite_json_required'))
def read(root,pin,limit=8*1024**2):
    path=Path(root)/pin[0];before=path.lstat()
    require(not path.is_symlink() and not getattr(before,'st_file_attributes',0)&0x400 and before.st_nlink==1
        and 0<before.st_size<=limit,'plain_bounded_pin_required')
    raw=path.read_bytes();after=path.lstat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
        and digest(raw)==pin[1],'source_or_evidence_changed');return raw
def module(root,pin,name):
    raw=read(root,pin,512*1024);value=ModuleType(name);value.__file__=str(Path(root)/pin[0]);sys.modules[name]=value
    exec(compile(raw,value.__file__,'exec'),value.__dict__);return value


def source_metadata(raw):
    """Exact independently qualified raw source; no Windows code run on LAB."""
    require(digest(raw)==RECOVERY_REPORT[1],'qualified_current_650_raw_required');value=parse(raw)
    cp=value['plan']['expected_durable'];require(value.get('state')=='windows_stopped_checkpoint_cpu_recovery_verified'
        and cp['sha256']==SOURCE_SHA and cp['bytes']==SOURCE_BYTES and all(cp[k]==v for k,v in PROGRESS.items())
        and value['original_ledger_pre_sha256']==value['original_ledger_post_sha256']==WINDOWS_LEDGER_SHA
        and value['original_ledger_unchanged'] is True and value['training_attempt_qualified'] is False
        and value['original_failure_rewritten'] is False,'source_650_proof_changed')
    return deepcopy(cp)


def lab_binding(old):
    require(type(old) is dict and old.get('settings_sha256')==SETTINGS_SHA,'source_binding_required')
    new=deepcopy(old);new['runtime_pins_fingerprint']=fingerprint([
        {'path':ASSETS+'/code/mnc_harness/adapters/dfine_worker.py','sha256':A5_SHA},
        {'path':ASSETS+'/code/mnc_harness/dfine_training.py','sha256':GEOMETRY_SHA}])
    require(new!=old,'distinct_backend_binding_required');return new


def retained650_context(root=PROJECT):
    """Immutable proof/source metadata only. Current-latest gate is separate."""
    owner=module(root,RECOVERY_PARENT,'_lab_return_windows650_validator');context=owner.prepare()
    raw=read(root,RECOVERY_REPORT);proof=owner.validate_success(parse(raw),context=context);cp=source_metadata(raw)
    qualified=parse(read(root,ROOT_PROOF));require(qualified.get('qualified') is True
        and qualified['report']['sha256']==RECOVERY_REPORT[1] and qualified['rng_restored'] is False
        and qualified['observed_tail_exposures_to_recompute']==317,'independent_source_qualification_required')
    old_lab=parse(read(root,(LAB_LEDGER,LAB_LEDGER_SHA)));old_windows=parse(read(root,(
        'qa-output/dfine-windows-training-v4-ef4be-pre-recovery-run.json',WINDOWS_LEDGER_SHA)))
    runtime_report=parse(read(root,CPU450_REPORT));registration=runtime_report['observability_generation_plan']['runtime_registration']
    original=parse(read(root,LAB_TRAIN_REPORT));arguments=original['spec']['command']['arguments'];pins=dict(original['spec']['command']['readonly_file_pins'])
    target_inputs={name:{'path':arguments[arguments.index(flag)+1],'sha256':pins[arguments[arguments.index(flag)+1]]}
        for name,flag in (('train_manifest','--train-manifest'),('settings','--settings'))}
    costs={'lab_original_four_attempts':deepcopy(old_lab['attempts']),'windows_original_five_attempts':deepcopy(old_windows['attempts']),
        'windows_source_recovery':{'report':{'path':RECOVERY_REPORT[0],'sha256':RECOVERY_REPORT[1]},'elapsed_wall_seconds':proof['cpu_cost']},
        'windows_observed_tail':deepcopy(context['plan']['snapshot']['journal']),'tail_exposures_to_recompute':317,
        'tail_is_durable_checkpoint':False,'old_lab_ledger_sha256':LAB_LEDGER_SHA,'old_windows_ledger_sha256':WINDOWS_LEDGER_SHA,
        'lab_source_recovery_links':deepcopy(old_lab.get('resource_yield_recoveries',[])),
        'lab_workflow_links':deepcopy(old_lab.get('resource_yield_workflows',{})),
        'windows_source_recovery_links':deepcopy(old_windows['source_recoveries']),'windows_original_anchor':deepcopy(old_windows['anchor'])}
    plan={'schema_version':1,'purpose':PURPOSE,'training_run_id':RUN,'training_identity_sha256':IDENTITY,
        'source_checkpoint':cp,'source_qualification':{'report':{'path':RECOVERY_REPORT[0],'sha256':RECOVERY_REPORT[1]},
            'independent_root_proof':{'path':ROOT_PROOF[0],'sha256':ROOT_PROOF[1]}},'old_binding':cp['binding'],
        'new_binding':lab_binding(cp['binding']),'settings_sha256':SETTINGS_SHA,**deepcopy(PROGRESS),'precision':dict(PRECISION),
        'checkpoint_protocol':'immutable_generation_commit_pointer_v1','runtime_registration':registration,'target_inputs':target_inputs,
        'source_runtime':{'platform':'win32','python':'3.12','torch':'2.9.1+cu128','manifest_sha256':'4054c1e7a00ad657b4cad27fb3e4a7afcac9f9e0a383fcedf2272a9ba24f18a2'},
        'destination_runtime':{'platform':'linux','python':'3.10','torch':'2.9.1+cu128'},'history':costs,
        'allowed_state_changes':['binding.runtime_pins_fingerprint'],'new_independent_generation_required':True,
        'old_lab_ledger_modified':False,'old_windows_ledger_modified':False,'rng_reset_allowed':False,
        'training_resume_authorized':False,'future_training_bitwise_identity_claimed':False}
    validate_plan(plan);return {'plan':plan,'source_raw':raw,'windows_validator':owner,'windows_context':context,'source_proof':proof}


def source_progress(checkpoint):
    progress={k:deepcopy(checkpoint[k]) for k in ('updates','committed_exposures','cursor')}
    u,e,cur=progress['updates'],progress['committed_exposures'],progress['cursor']
    require(type(u) is int and 650<u<=700 and type(e) is int and type(cur) is dict
        and set(cur)=={'epoch','index'} and all(type(cur[k]) is int for k in cur)
        and 0<=cur['epoch']<40 and 0<=cur['index']<998 and cur['index']%16==0
        and e==998*cur['epoch']+cur['index'] and u==63*cur['epoch']+cur['index']//16,
        'qualified_V6_advanced_tip_required')
    return progress


def replay_closed_v6(activation,source_registration,root):
    """Same frozen activation validator, with only its ledger read mapped.

    Later V7 rows may exist. The exact completed six-row snapshot is the V6
    validator input; no live ledger is replaced, truncated, or written.
    """
    row=source_registration['windows_history'];history_path=Path(root)/row['path']
    history_raw=read(root,(row['path'],row['sha256']));history=parse(history_raw)
    require(type(history.get('attempts')) is list and len(history['attempts'])==6
        and all(history.get(k) is None for k in ('active_job_id','active_stage_job_id','active_stage_role')),
        'closed_six_row_V6_history_required')
    parent=activation.core_parent();context=parent.prepare()
    context['training_activation_provenance']=activation.activation_provenance(parent)
    class ReadOnlyLedgerInput:
        def __truediv__(self,name):
            require(name=='run.json','only_frozen_ledger_read_mapping_allowed')
            read(root,(row['path'],row['sha256']));return history_path
    parent.ROOT=ReadOnlyLedgerInput()
    original=activation.core_parent
    activation.core_parent=lambda:parent
    try:
        pin=source_registration['report'];raw=read(root,(pin['path'],pin['sha256']))
        proof=activation.validate_success(parse(raw),context=context)
    finally:activation.core_parent=original
    require(proof['retained_ledger_sha256']==row['sha256'],'exact_closed_history_replay_required')
    # Runtime/lock consumers retain the real original ROOT in their own namespace.
    restored=activation.core_parent()
    return context,raw,proof,restored,history_raw


def known_closed7_failure(root,registration,qualified,closed6):
    expected={key:{'path':pair[0],'sha256':pair[1]} for key,pair in KNOWN_V7_FAILURE.items()}
    require(registration==expected,'only_exact_known_closed_V7_failure_suffix_allowed')
    rows={key:parse(read(root,pair)) for key,pair in KNOWN_V7_FAILURE.items() if key!='activation'}
    previous=module(root,KNOWN_V7_FAILURE['activation'],'_return_known_V7_failure_validator')
    parent=previous.core_parent();provenance=previous.activation_provenance(parent)
    stage=rows['stage'];attempt=rows['attempt'];history=rows['history'];old=parse(closed6)
    parent.c.native(stage,gpu=True)
    metadata=parent.c.load(PROJECT/parent.c.MIGRATION['contract'][0],parent.c.MIGRATION['contract'][1],
        '_return_known_V7_publication_reader')
    actual_registration=metadata.parse(metadata.bounded_raw(parent.REGISTRATION,parent.REGISTRATION_SHA,65536))
    parent.c.validate_stage_publication(stage,actual_registration)
    checked_sources={}
    for row in actual_registration['sources'].values():
        read(root,(row['path'],row['sha256']),512*1024);checked_sources[str(Path(root)/row['path'])]=row['sha256']
    for key in ('entrypoint','core_parent','contract','activation_registration','core_registration'):
        value=provenance[key] if key!='entrypoint' else {'path':provenance['entrypoint'],'sha256':provenance['entrypoint_sha256']}
        read(root,(value['path'],value['sha256']),512*1024);checked_sources[str(Path(root)/value['path'])]=value['sha256']
    marker=parent.ROOT/stage['job_id']/'control-publication-receipt.json'
    marker_raw=metadata.bounded_raw(marker,limit=65536);checked_sources[str(marker)]=digest(marker_raw)
    elapsed=12.28100000001723;attempt_pin={'path':str(Path(root)/KNOWN_V7_FAILURE['attempt'][0]),'sha256':KNOWN_V7_FAILURE['attempt'][1]}
    require(history.get('attempts',[])[:6]==old['attempts'] and len(history['attempts'])==7
        and all(history.get(key)==old.get(key) for key in ('anchor','capability_report','source_recoveries'))
        and history['attempts'][-1]=={'report':attempt_pin,'state':'not_qualified','elapsed_wall_seconds':elapsed}
        and history.get('state')=='blocked'
        and all(history.get(key) is None for key in ('active_job_id','active_stage_job_id','active_stage_role')),
        'exact_six_success_history_plus_one_failed_cost_required')
    require(attempt.get('state')=='not_qualified' and attempt.get('qualification') is None and attempt.get('audit_stage') is None
        and attempt.get('elapsed_wall_seconds')==elapsed and attempt.get('initial_resume')==qualified['durable_checkpoint']
        and attempt.get('initial_qualified_report')==qualified['original_attempt_report']
        and attempt.get('training_activation_provenance')==stage.get('training_activation_provenance')==provenance
        and attempt.get('source_registration_sha256')==stage.get('source_registration_sha256')==parent.REGISTRATION_SHA
        and canonical(stage)==canonical({**attempt['gpu_stage'],'training_activation_provenance':provenance})
        and attempt.get('gpu_report')=={'path':str(Path(root)/KNOWN_V7_FAILURE['stage'][0]),'sha256':KNOWN_V7_FAILURE['stage'][1]},
        'actual_failed_V7_provenance_and_same_700_required')
    require(stage.get('error_type')=='ValueError' and stage.get('error_code')=='dfine_windows_train_pilot_gpu_observation_gap'
        and all(stage.get(key) is None for key in ('result.json','failure.json','training/numeric-diagnostics.json','training/training-result.json'))
        and stage.get('gpu_used') is None and rows['root_RCA'].get('new_training_progress_observed') is False
        and rows['root_RCA'].get('same_source_retry_or_history_reset_allowed') is False,
        'known_telemetry_failure_not_new_training_progress_required')
    return {'pins':expected,'source_pins':checked_sources,'failed_attempt':history['attempts'][-1],'elapsed_wall_seconds':elapsed,
        'cleanup_verified':True,'gpu_cleanup_verified':True,'remaining_processes':0,'qualification':False,
        'new_qualified_progress':False,'failed_child_GPU_use_proven':None},read(root,KNOWN_V7_FAILURE['history'])


def prepare(root=PROJECT,*,source_registration=None):
    """Only a Root-pinned completed V6 attempt is a new return source."""
    require(type(source_registration) is dict and set(source_registration) in (
        {'activation','report','windows_history'},{'activation','report','windows_history','known_failed_suffix'}),
        'actual_V6_source_registration_pending')
    for key,row in source_registration.items():
        if key=='known_failed_suffix':continue
        require(type(row) is dict and set(row)=={'path','sha256'} and type(row['path']) is str and sha(row['sha256']),
            'exact_V6_source_pin_required')
    pin=source_registration['activation'];require(pin['path']=='tools/run-dfine-windows-training-activated-v6.py',
        'fixed_V6_activation_required')
    activation=module(root,(pin['path'],pin['sha256']),'_return_actual_V6_activation')
    windows_context,raw,proof,validator,history_raw=replay_closed_v6(activation,source_registration,root)
    row=source_registration['report'];report=parse(raw);cp=deepcopy(proof['durable_checkpoint'])
    progress=source_progress(cp)
    require(report.get('gpu_stage',{}).get('cleanup_verified') is True
        and report.get('gpu_stage',{}).get('gpu_cleanup_verified') is True
        and report.get('audit_stage',{}).get('cleanup_verified') is True and report.get('state')=='windows_training_chunk_paused'
        and report.get('qualification',{}).get('durable_checkpoint')==cp and proof.get('performance_qualified') is False
        and proof.get('training_completed') is False and cp.get('binding')==windows_context['binding']
        and type(cp.get('bytes')) is int and 0<cp['bytes']<=LIMIT and sha(cp.get('sha256')),
        'actual_closed_V6_training_and_CPU_audit_required')
    history_pin=source_registration['windows_history']
    history=parse(history_raw)
    require(history.get('active_job_id') is None and history.get('active_attempt_id') is None
        and history.get('active_protected_job_id') is None and type(history.get('attempts')) is list
        and history['attempts'][-1].get('report')==proof['original_attempt_report']
        and proof['original_attempt_report']['sha256']==row['sha256']
        and Path(proof['original_attempt_report']['path']).resolve()==(Path(root)/row['path']).resolve()
        and history_pin['sha256']==proof['retained_ledger_sha256'],
        'immutable_closed_latest_windows_history_required')
    base=retained650_context(root);plan=deepcopy(base['plan'])
    plan.update(purpose='qualified_V6_tip_to_lab_same_run_binding_migration_v1',source_checkpoint=cp,
        source_qualification={'report':row,'activation':pin,'windows_history':history_pin},old_binding=cp['binding'],
        new_binding=lab_binding(cp['binding']),**progress)
    plan['history'].update(windows_qualified_tip_history=history,windows_qualified_tip_history_sha256=history_pin['sha256'],
        qualified_V6_source_report=row,prior650_history_preserved=True)
    execution_history_raw=history_raw
    if 'known_failed_suffix' in source_registration:
        failure,execution_history_raw=known_closed7_failure(root,source_registration['known_failed_suffix'],proof,history_raw)
        plan['history']['known_post_source_failed_suffix']=failure
        plan['source_qualification']['execution_history']=source_registration['known_failed_suffix']['history']
    validate_plan(plan)
    return {**base,'plan':plan,'source_raw':raw,'source_proof':proof,'windows_validator':validator,
        'windows_activation':activation,'windows_context':windows_context,'source_registration':deepcopy(source_registration),
        'windows_history_raw':execution_history_raw}


def registered_source_metadata(raw,plan):
    validate_plan(plan)
    if plan['purpose']==PURPOSE:return source_metadata(raw)
    require(digest(raw)==plan['source_qualification']['report']['sha256'],'registered_V6_report_raw_changed')
    report=parse(raw);cp=report.get('qualification',{}).get('durable_checkpoint')
    require(report.get('state')=='windows_training_chunk_paused'
        and report.get('gpu_stage',{}).get('cleanup_verified') is True
        and report.get('gpu_stage',{}).get('gpu_cleanup_verified') is True
        and report.get('qualification',{}).get('training_completed') is False and report.get('audit_stage',{}).get('cleanup_verified') is True
        and cp==plan['source_checkpoint'],'actual_registered_V6_source_metadata_required')
    source_progress(cp);return deepcopy(cp)


def validate_plan(plan):
    advanced=plan.get('purpose')=='qualified_V6_tip_to_lab_same_run_binding_migration_v1'
    expected=source_progress(plan['source_checkpoint']) if advanced else PROGRESS
    cp=plan.get('source_checkpoint') or {}
    require(type(plan) is dict and plan.get('schema_version')==1 and plan.get('purpose') in (PURPOSE,'qualified_V6_tip_to_lab_same_run_binding_migration_v1')
        and plan.get('training_run_id')==RUN and plan.get('training_identity_sha256')==IDENTITY
        and all(type(plan.get(k)) is type(v) and plan[k]==v for k,v in expected.items())
        and plan.get('old_binding')==plan.get('source_checkpoint',{}).get('binding')
        and plan.get('new_binding')==lab_binding(plan['old_binding']) and plan.get('settings_sha256')==SETTINGS_SHA
        and sha(cp.get('sha256')) and type(cp.get('bytes')) is int and 0<cp['bytes']<=LIMIT
        and (advanced or (cp['sha256']==SOURCE_SHA and cp['bytes']==SOURCE_BYTES))
        and plan.get('precision')==PRECISION and plan.get('checkpoint_protocol')=='immutable_generation_commit_pointer_v1'
        and fingerprint(plan.get('runtime_registration'))==RUNTIME_REGISTRATION_SHA and plan.get('target_inputs')==TARGET_INPUTS
        and plan.get('allowed_state_changes')==['binding.runtime_pins_fingerprint']
        and plan.get('new_independent_generation_required') is True
        and all(plan.get(k) is False for k in ('old_lab_ledger_modified','old_windows_ledger_modified','rng_reset_allowed',
            'training_resume_authorized','future_training_bitwise_identity_claimed')),'fixed_latest_650_plan_required')
    return plan


def current_latest(root,context):
    """Execution only: exact latest tip and owner under both original locks."""
    plan=context['plan'];read(root,(LAB_LEDGER,LAB_LEDGER_SHA))
    if plan['purpose']==PURPOSE:
        read(root,(WINDOWS_LEDGER,WINDOWS_LEDGER_SHA));source_report=RECOVERY_REPORT[1]
    else:
        pin=plan['source_qualification'].get('execution_history',plan['source_qualification']['windows_history'])
        read(root,(WINDOWS_LEDGER,pin['sha256']))
        source_report=plan['source_qualification']['report']['sha256']
    context['windows_validator'].unchanged(context['windows_context'])
    require('backend_owner' in context,'shared_backend_owner_source_not_registered')
    kwargs={'expected_sid':context['registry_expected_sid'],'sid_reader':context['registry_sid_reader']}
    progress={k:plan[k] for k in PROGRESS};cp=plan['source_checkpoint']
    value,_=context['backend_owner'].read(root,**kwargs)
    require(value['selected_backend']=='lab_cuda' and value['latest']['source_report']['sha256']==source_report
        and value['latest']['payload_sha256']==cp['sha256'] and all(value['latest'][k]==v for k,v in progress.items()),
        'actual_current_latest_or_backend_changed')
    if context.get('backend_owner_active') is None:
        context['backend_owner'].require_latest(root,expected_source_report_sha256=source_report,
            expected_payload_sha256=cp['sha256'],progress=progress,requested_backend='lab_cuda',**kwargs)
    else:require(value['active']==context['backend_owner_active'],'actual_own_backend_owner_changed')
    return True


def preserved(state,plan,torch):
    validate_plan(plan)
    require(type(state) is dict and set(state)==PRESERVED|{'binding','checkpoint_protocol'}
        and state['binding']==plan['old_binding'] and state['checkpoint_protocol']==plan['checkpoint_protocol']
        and fingerprint(state['settings'])==SETTINGS_SHA and state['purpose']=='training' and state['schema_version']==1
        and state['gradients_pending'] is False and state['scaler']=={}
        and all(type(state.get(k)) is type(v) and state[k]==v for k,v in {**{k:plan[k] for k in PROGRESS},**PRECISION}.items())
        and type(state['model']) is dict and bool(state['model']) and type(state['optimizer']) is dict
        and set(state['optimizer'])=={'state','param_groups'},'exact_saved_training_state_required')
    python=state['python_rng'];require(type(python) is tuple and len(python)==3 and python[0]==3
        and type(python[0]) is int and type(python[1]) is tuple and len(python[1])==625
        and all(type(x) is int and 0<=x<2**32 for x in python[1][:-1]) and type(python[1][-1]) is int
        and 0<=python[1][-1]<=624 and (python[2] is None or type(python[2]) is float and math.isfinite(python[2]))
        and type(state['cuda_rng']) is list and len(state['cuda_rng'])==1,'saved_python_cuda_rng_schema_required')
    for row in (state['torch_rng'],*state['cuda_rng']):
        require(isinstance(row,torch.Tensor) and row.device.type=='cpu' and str(row.dtype)=='torch.uint8'
            and len(row.shape)==1 and type(row.shape[0]) is int and 0<row.shape[0]<=65536,'saved_rng_bytes_required')
    return {k:state[k] for k in PRESERVED}


def rebind_state(state,plan,torch,monitor,reference):
    before=reference.fingerprint_state(preserved(state,plan,torch),torch,monitor)
    migrated=dict(state);migrated['binding']=deepcopy(plan['new_binding'])
    require(reference.fingerprint_state({k:migrated[k] for k in PRESERVED},torch,monitor)==before,'saved_state_changed')
    return migrated,before


def verify_reload(original,migrated,reloaded,plan,torch,monitor,reference):
    require(type(reloaded) is dict and set(reloaded)==set(original) and reloaded['binding']==plan['new_binding']
        and reloaded['checkpoint_protocol']==plan['checkpoint_protocol'],'new_binding_reload_required')
    fingerprints=[reference.fingerprint_state({k:v[k] for k in PRESERVED},torch,monitor) for v in (original,migrated,reloaded)]
    require(fingerprints[0]==fingerprints[1]==fingerprints[2],'model_optimizer_rng_cursor_not_byte_equal')
    return {'source':fingerprints[0],'before_serialization':fingerprints[1],'after_cpu_reload':fingerprints[2],
        'all_preserved_fields_equal':True,'allowed_changes':['binding.runtime_pins_fingerprint'],'rng_restored':False,
        'future_training_bitwise_identity_claimed':False}


def staged_source_path(job):
    require(type(job) is str and str(UUID(job))==job,'canonical_job_required');return ROOT+'/'+job+'/input/windows-source.pth'


def validate_result(value,plan,job):
    validate_plan(plan);cwd=ROOT+'/'+job
    require(type(value) is dict and value.get('state')==STATE and value.get('job_id')==job
        and value.get('plan_sha256')==fingerprint(plan) and value.get('source_payload_sha256_before')==value.get('source_payload_sha256_after')==plan['source_checkpoint']['sha256']
        and value.get('source_identity_stable') is True and value.get('runtime_before')==value.get('runtime_after')
        and value.get('runtime_before',{}).get('state')=='full_exact_inventory_and_sha256_verified'
        and value['runtime_before'].get('registration')==plan['runtime_registration']
        and all(value['runtime_before'].get(k)==plan['runtime_registration'][k] for k in ('file_count','site_bytes','tree_sha256'))
        and type(value['runtime_before'].get('directory_count')) is int and value['runtime_before']['directory_count']>0
        and value.get('state_equality',{}).get('all_preserved_fields_equal') is True
        and value['state_equality']['source']==value['state_equality']['before_serialization']==value['state_equality']['after_cpu_reload']
        and sha(value['state_equality']['source'].get('sha256'))
        and all(value.get(k) is False for k in ('gpu_context_created','rng_restored','model_constructed','optimizer_constructed',
            'training_resume_authorized','old_ledgers_modified','future_training_bitwise_identity_claimed')),'actual_cpu_state_equality_required')
    require(value.get('inputs_before')==value.get('inputs_after') and type(value.get('inputs_before')) is dict
        and value['inputs_before'].get('image_count')==542 and type(value['inputs_before']['image_count']) is int
        and value['inputs_before'].get('train_member_fingerprint')==plan['new_binding']['train_member_fingerprint']
        and value['inputs_before'].get('source_tree_fingerprint')==plan['new_binding']['source_tree_fingerprint']
        and value['inputs_before'].get('settings_sha256')==SETTINGS_SHA,'full_target_training_inputs_required')
    require(value.get('source_pins_before')==value.get('source_pins_after')==TRANSACTION_PINS,'actual_complete_transaction_source_pins_required')
    require(type(value.get('cpu_pressure_checks')) is int and value['cpu_pressure_checks']>0
        and type(value.get('maximum_cpu_pressure_sample_gap_seconds')) in (int,float)
        and math.isfinite(value['maximum_cpu_pressure_sample_gap_seconds']) and 0<=value['maximum_cpu_pressure_sample_gap_seconds']<=2,
        'actual_cpu_pressure_observation_required')
    cp=value['durable_checkpoint'];require(cp.get('path','').startswith(cwd+'/training/checkpoints/checkpoint-u%08d-'%plan['updates'])
        and cp.get('binding')==plan['new_binding'] and all(cp.get(k)==v for k,v in {k:plan[k] for k in PROGRESS}.items()) and sha(cp.get('sha256'))
        and type(cp.get('bytes')) is int and 0<cp['bytes']<=LIMIT,'new_owned_650_generation_required')
    destination=value.get('destination') or {};require(destination.get('checkpoint')=={k:cp[k] for k in ('path','sha256','bytes')}
        and destination.get('payload_bytes_reverified') is True,'destination_byte_readback_required')
    rows={}
    for name in ('checkpoint_pointer','checkpoint_commit','checkpoint_receipt'):
        row=destination.get(name) or {};raw=base64.b64decode(row.get('raw_base64',''),validate=True)
        require(type(row.get('bytes')) is int and 0<len(raw)<=16384 and len(raw)==row['bytes'] and digest(raw)==row.get('sha256')
            and parse(raw)==row.get('value') and type(row.get('identity',{}).get('device')) is int
            and type(row.get('identity',{}).get('inode')) is int and row['identity']['device']>=0 and row['identity']['inode']>0
            and row.get('identity')=={'device':row.get('identity',{}).get('device'),
                'inode':row.get('identity',{}).get('inode'),'uid':1015,'mode':'0600','nlink':1,'regular_file':True},'actual_owned_publication_raw_required')
        rows[name]=row
    pointer=rows['checkpoint_pointer']['value'];commit=rows['checkpoint_commit']['value'];side=rows['checkpoint_receipt']['value']
    generation=pointer.get('generation_id');require(type(generation) is str and re.fullmatch('checkpoint-u%08d-[0-9a-f]{32}'%plan['updates'],generation) is not None,
        'new_canonical_generation_required')
    folder=cwd+'/training';store=folder+'/checkpoints/'+generation
    require(rows['checkpoint_pointer']['path']==folder+'/latest.checkpoint.json' and rows['checkpoint_commit']['path']==store+'.commit.json'
        and rows['checkpoint_receipt']['path']==store+'.receipt.json' and cp['path']==store+'.pth'
        and pointer.get('selection')=='latest' and pointer.get('purpose')=='dfine_training_checkpoint_pointer_v1'
        and pointer.get('checkpoint_protocol')==plan['checkpoint_protocol']
        and commit.get('purpose')=='dfine_training_checkpoint_commit_v1' and side.get('purpose')=='training'
        and pointer.get('commit')=={'path':'checkpoints/'+generation+'.commit.json','sha256':rows['checkpoint_commit']['sha256'],'bytes':rows['checkpoint_commit']['bytes']}
        and commit.get('payload')=={'path':'checkpoints/'+generation+'.pth','sha256':cp['sha256'],'bytes':cp['bytes']}
        and commit.get('receipt')=={'path':'checkpoints/'+generation+'.receipt.json','sha256':rows['checkpoint_receipt']['sha256'],'bytes':rows['checkpoint_receipt']['bytes']}
        and commit.get('previous_commit') is None and commit.get('binding_sha256')==fingerprint(plan['new_binding'])
        and side.get('binding')==plan['new_binding'] and side.get('sha256')==cp['sha256'] and side.get('bytes')==cp['bytes']
        and side.get('path')==generation+'.pth','new_generation_closure_required')
    for row in (commit,side):
        require(row.get('publication_source_sha256')==A5_SHA and row.get('generation_id')==generation
            and row.get('checkpoint_protocol')==plan['checkpoint_protocol'] and row.get('settings_sha256')==SETTINGS_SHA
            and row.get('gradients_pending') is False and all(type(row.get(k)) is type(v) and row[k]==v for k,v in {**{k:plan[k] for k in PROGRESS},**PRECISION}.items())
            and row.get('migration_attestation_sha256')==fingerprint(value['attestation']),'actual_a5_publication_required')
    att=value['attestation'];require(att.get('plan_sha256')==fingerprint(plan) and att.get('source_state')==value['state_equality']['source']
        and att.get('migration_helper_sha256')==value['helper_sha256'] and att.get('actual_publication_function_sha256')==A5_SHA
        and att.get('old_binding')==plan['old_binding'] and att.get('new_binding')==plan['new_binding']
        and att.get('allowed_changes')==['binding.runtime_pins_fingerprint'] and att.get('rng_restored') is False
        and att.get('training_resume_authorized') is False and att.get('future_training_bitwise_identity_claimed') is False,'separate_helper_attestation_required')
    return {**cp,'settings_sha256':SETTINGS_SHA,'purpose':'training','gradients_pending':False,'checkpoint_protocol':plan['checkpoint_protocol'],
        **PRECISION,'pointer':{k:rows['checkpoint_pointer'][k] for k in ('path','sha256')},
        'commit':{k:rows['checkpoint_commit'][k] for k in ('path','sha256')},'receipt':{k:rows['checkpoint_receipt'][k] for k in ('path','sha256')}}


def validate_staged_cpu_report(report,*,guard,expected_parent_sha256,expected_contract_sha256,expected_helper_sha256):
    """Pure immutable CPU-proof replay for the remote TRAIN approval gate."""
    require(all(sha(v) for v in (expected_parent_sha256,expected_contract_sha256,expected_helper_sha256)),
        'registered_CPU_migration_sources_required')
    plan=report.get('plan');validate_plan(plan)
    require(plan['purpose']=='qualified_V6_tip_to_lab_same_run_binding_migration_v1','advanced_V6_source_required')
    job=report.get('job_id');staged_source_path(job);data=report['spec'];command=dict(data['command'])
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(v) for v in command['readonly_file_pins'])
    spec=guard.JobSpec(**{**data,'command':guard.ReviewedCommand(**command),'policy':guard.GuardPolicy(**data['policy'])})
    expected=guard.GuardPolicy(mode='cpu',max_runtime_seconds=900,lease_ttl_seconds=5,
        host_memory_reserve_bytes=32*1024**3,shared_authorized_ref='user:2026-10-16-sharing-performance-development')
    require(spec.job_id==job and spec.own_uid==1015 and spec.approved_root==ROOT and spec.cwd==ROOT+'/'+job
        and spec.gpu_uuid is None and spec.policy==expected and spec.guardian_sha256==CPU_GUARD[1]
        and spec.guardian_path==spec.cwd+'/lab_owned_worker_reap_guard.py'
        and spec.command.entrypoint==spec.cwd+'/migrate-dfine-lab-return-checkpoint.py'
        and spec.command.entrypoint_sha256==expected_helper_sha256
        and spec.command.python_executable=='/usr/bin/python3.10'
        and spec.command.python_sha256=='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
        and spec.command.arguments==('--execute','--plan-sha256',fingerprint(plan),'--contract-sha256',expected_contract_sha256,
            '--source-sha256',expected_helper_sha256)
        and dict(spec.command.readonly_file_pins).get(spec.cwd+'/return-contract.py')==expected_contract_sha256
        and report.get('state')==STATE and type(report.get('exit_code')) is int and report['exit_code']==0
        and report.get('cleanup_verified') is True and report.get('ssh_connection_closed') is True
        and report.get('old_ledgers_unchanged') is True and report.get('backend_owner_cleared_after_actual_cleanup') is True,
        'actual_closed_registered_CPU_migration_required')
    sources=report.get('source_pins') or {}
    for basename,pin in (('run-lab-dfine-return-migration.py',expected_parent_sha256),
            ('dfine_lab_return_migration.py',expected_contract_sha256),('migrate-dfine-lab-return-checkpoint.py',expected_helper_sha256)):
        require([v for k,v in sources.items() if k.replace(chr(92),'/').endswith('/'+basename)]==[pin],
            'actual_CPU_source_provenance_required')
    audits=report.get('post_exit_audit',{}).get('cleanup_observations');require(type(audits) is list and len(audits)==2,'two_CPU_cleanup_observations_required')
    previous=None
    for audit in audits:
        snap=audit['snapshot'];observed=audit['observed_monotonic'];receipt=audit['receipt']
        require(type(observed) in (int,float) and math.isfinite(observed) and type(snap.get('observed_monotonic')) in (int,float)
            and 0<=observed-snap['observed_monotonic']<=spec.policy.max_snapshot_age_seconds
            and (previous is None or observed>previous) and receipt.get('job_id')==job
            and receipt.get('guardian_sha256')==CPU_GUARD[1] and receipt.get('state')=='worker_succeeded'
            and receipt.get('worker_cleanup_verified') is True and audit.get('source_pins_unchanged') is True,
            'fresh_successful_CPU_observation_required')
        processes=tuple(guard.GpuProcess(**v) for v in snap['gpu_processes'])
        clean=guard.finalize_cleanup(receipt,unit_inactive=audit.get('unit_inactive'),cgroup_members=audit['cgroup_members'],
            gpu_processes=processes,gpu_telemetry_complete=snap.get('gpu_telemetry_complete'),guardian_identity_absent=audit.get('guardian_identity_absent'))
        require(clean.get('cleanup_verified') is True and clean.get('remaining_owned_gpu_processes')==0
            and audit.get('owned_cwd_processes')==[] and audit.get('proc_scan_complete') is True,'actual_typed_CPU_cleanup_required')
        previous=observed
    audit=report['post_exit_audit'];raw=base64.b64decode(audit['result_raw_base64'],validate=True)
    require(len(raw)<=2*1024**2 and digest(raw)==audit['result_sha256'],'actual_CPU_result_raw_required')
    value=parse(raw);require(value.get('contract_sha256')==expected_contract_sha256 and value.get('helper_sha256')==expected_helper_sha256,
        'actual_CPU_result_sources_required')
    durable=validate_result(value,plan,job)
    require(type(report.get('elapsed_wall_seconds')) in (int,float) and math.isfinite(report['elapsed_wall_seconds'])
        and report['elapsed_wall_seconds']>0,'actual_CPU_cost_required')
    return {'state':STATE,'durable_checkpoint':durable,'plan':plan,'training_resume_authorized':False,
        'elapsed_wall_seconds':report['elapsed_wall_seconds'],'destination':value['destination']}
