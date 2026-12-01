"""Separate CPU verification of one stopped Windows publication; no retry authority."""
from __future__ import annotations
import base64
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import stat
import sys
from types import ModuleType,SimpleNamespace

PROJECT=Path(__file__).resolve().parents[1]
TRAIN_PARENT=('tools/run-dfine-windows-training-v4.py','429775e5d5063fe3488a8f091ba7221a77f59cc8bb99b12b8beb66d622d5df6c')
TRAIN_CONTRACT=('mnc_harness/dfine_windows_training_contract_v4.py','737d570d327698651732fb36b45b191a959ce5c73b2bf35eaca0898bf29aec3a')
TRAIN_WORKER=('mnc_harness/adapters/dfine_windows_training_worker_v4.py','c9aee60241db4bf41f5c516fa5f5614108d37cf85d4eb64d666cd50cb711365d')
TRAIN_ACTIVATION=('tools/run-dfine-windows-training-activated-v4.py','cbd45ac60f290b01da04ad8ecf52f3e46c888857ae6a91324ea2867605529ec8')
TRAIN_REGISTRATION=('configs/dfine-windows-training-v4.json','f522daab6c6444c525078074811e3d3f9f87e05965d577773bc296079aebb485')
STOPPED_LEDGER=('qa-output/dfine-windows-training-v4-ef4be-pre-recovery-run.json','a020958c0a9ccbc1c072ab1af00f702962a0459ee945678927e552e707e53ba9')
STOPPED_ATTEMPT=('qa-output/dfine-windows-training-v4/00000000-0000-4000-8000-d34b66cde0bd-attempt.json','9e51e3c732fc9210f3951897912b316a92546c1ddda0a692c5caa5bb8c82882b')
STOPPED_GPU=('qa-output/dfine-windows-training-v4/00000000-0000-4000-8000-ae5563a9789a.json','aec9067abbde059e37c8c14b64dac07029d9719e107a2a1a90a74866cd2e05ea')
STOPPED_JOB='00000000-0000-4000-8000-ae5563a9789a'
SELECTED=PROJECT/'runtime/dfine-windows-training-v2'/STOPPED_JOB/'training'
LIVE_LEDGER=PROJECT/'runtime/dfine-windows-training-v2/run.json'
POINTER_SHA='0d289bb46bd77c24146057cf16366b6d882e61ad3cea3e1555e16b0f1bb9f23b'
PAYLOAD_SHA='45d6b9a8ef6c08f55dbdfb0ce92b3a0b6ba5cc5c46783a829180f6cff463edfb'
PAYLOAD_BYTES=751602840
PROGRESS={'cursor':{'epoch':10,'index':320},'updates':650,'committed_exposures':10300}
JOURNAL_SHA='1b47b5e389c94b9e4f19d321fc89c917a84c5337d45d6a579e5a6b37457d3707'
CPU_WORKER_SHA='6b26973b9bf7290ee16b3838c7fd54a5245c2d1ed9bf7a47857b7ab53eed5255'
SOURCES={'contract':'mnc_harness/dfine_windows_checkpoint_recovery_v1.py','parent':'tools/run-dfine-windows-checkpoint-recovery-v1.py',
    'worker':'tools/verify-dfine-windows-checkpoint-recovery-v1.py','io':'mnc_harness/dfine_windows_training_io.py',
    'runtime':'profiles/dfine-windows-training-v4/mnc_harness/dfine_windows_runtime.py',
    'parent_guard':'profiles/dfine-windows-training-v4/mnc_harness/dfine_windows_parent_guard.py',
    'control_publisher':'mnc_harness/dfine_windows_control_publish.py','diagnostics':'mnc_harness/dfine_windows_training_diagnostics.py'}
FIXED_CONTROL_SOURCES={'parent_guard':'2343918a3a919e22e99fed3c9054f48bc541e47619e21a15154872590f3575cc',
    'control_publisher':'df21c0e424fdbc98373668faab6765b356ba0b99aa93bea530e404b142135aae'}
LIMITS={'gpu_uuid':'GPU-00000000-0000-4000-8000-755f55d0b2f8','job_memory_max_bytes':12*1024**3}
RUN='00000000-0000-4000-8000-9b15371571e9'
GPU='GPU-00000000-0000-4000-8000-755f55d0b2f8'


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(v):return digest(canonical(v))
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def require(ok,code):
    if ok is not True:raise ValueError('dfine_windows_train_recovery_'+code)


def load(pin,name):
    path=PROJECT/pin[0];raw=path.read_bytes();require(0<len(raw)<=512*1024 and digest(raw)==pin[1],'source_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value;exec(compile(raw,str(path),'exec'),value.__dict__);return value


def registration(value):
    require(type(value) is dict and set(value)=={'schema_version','purpose','configuration','sources','training_registration'}
        and type(value['schema_version']) is int and value['schema_version']==1
        and value['purpose']=='reviewed_windows_stopped_checkpoint_cpu_recovery_v1'
        and value['training_registration']=={'path':TRAIN_REGISTRATION[0],'sha256':TRAIN_REGISTRATION[1]}
        and type(value['sources']) is dict and set(value['sources'])==set(SOURCES),'fixed_cpu_registration_required')
    for key,relative in SOURCES.items():
        pin=value['sources'][key];require(type(pin) is dict and set(pin)=={'path','sha256'} and pin['path']==relative
            and type(pin['sha256']) is str and re.fullmatch('[0-9a-f]{64}',pin['sha256']) is not None,'source_closure_required')
        if key in FIXED_CONTROL_SOURCES:require(pin['sha256']==FIXED_CONTROL_SOURCES[key],'fixed_control_changed')
    require(value['sources']['worker']['sha256']==CPU_WORKER_SHA,'registered_cpu_worker_required')
    return value


def history(core,context,mc):
    raw=mc.bounded_raw(PROJECT/STOPPED_LEDGER[0],STOPPED_LEDGER[1]);old=mc.parse(raw)
    require(old.get('state')=='blocked'
        and all(old.get(k) is None for k in ('active_job_id','active_stage_job_id','active_stage_role'))
        and len(old.get('attempts',[]))==5,'same_stopped_five_rows_required')
    prior=mc.parse(mc.bounded_raw(PROJECT/core.c.MEMORY_PROFILE_RECOVERY['original_ledger']['path'],
        core.c.MEMORY_PROFILE_RECOVERY['original_ledger']['sha256']))
    expected_links=[*prior['source_recoveries'],{'purpose':'registered_windows_local_memory_profile_successor_v1',
        'predecessor':context['memory_profile_recovery'],'successor_registration_sha256':fingerprint(context['registration'])}]
    require(old['anchor']==prior['anchor'] and old['attempts'][:2]==prior['attempts']
        and old.get('source_recoveries')==expected_links,'original_failure_cost_links_changed')
    initial=context['initial_resume'];qualified=[]
    for index,row in enumerate(old['attempts'][2:4]):
        attempt=mc.parse(mc.bounded_raw(row['report']['path'],row['report']['sha256']))
        require(attempt['initial_resume']==initial and finite(row['elapsed_wall_seconds']) and row['elapsed_wall_seconds']>0
            and attempt['elapsed_wall_seconds']==row['elapsed_wall_seconds'],'qualified_prefix_cost_changed')
        proof=core.c.classify(attempt,registration_value=context['registration'],initial_resume=initial,io=context['io'])
        require(proof==attempt.get('qualification') and attempt.get('state')==row['state']==proof['state']
            and (index!=0 or attempt['mode']=='resume_capability'),'qualified_prefix_required')
        for name in ('gpu','audit'):
            require(mc.parse(mc.bounded_raw(attempt[name+'_report']['path'],attempt[name+'_report']['sha256']))==attempt[name+'_stage'],
                'qualified_stage_raw_changed')
        qualified.append(row['report']);initial=proof['durable_checkpoint']
    require(initial['updates']==600 and initial['committed_exposures']==9510 and initial['cursor']=={'epoch':9,'index':528},'last_qualified_600_required')
    raw_attempt=mc.bounded_raw(PROJECT/STOPPED_ATTEMPT[0],STOPPED_ATTEMPT[1]);attempt=mc.parse(raw_attempt)
    stage=mc.parse(mc.bounded_raw(PROJECT/STOPPED_GPU[0],STOPPED_GPU[1]));core.c.native(stage,gpu=True)
    require(attempt.get('initial_resume')==initial and attempt.get('gpu_stage')==stage and attempt.get('audit_stage') is None
        and attempt.get('qualification') is None and attempt.get('state')=='not_qualified'
        and attempt['elapsed_wall_seconds']==773.765000000014 and stage.get('job_id')==STOPPED_JOB
        and stage.get('error_type')=='ValueError' and stage.get('error_code') is None
        and stage.get('parent_error_diagnostic',{}).get('frames')==[{'function':'own_stage','line':304,'source':'run-dfine-windows-training-v4.py'}]
        and stage.get('failure.json') is None and stage.get('result.json') is None,'exact_unknown_observation_stop_required')
    require(old['attempts'][-1]=={'report':{'path':str(PROJECT/STOPPED_ATTEMPT[0]),'sha256':STOPPED_ATTEMPT[1]},
        'state':'not_qualified','elapsed_wall_seconds':attempt['elapsed_wall_seconds']},'stopped_attempt_cost_changed')
    return old,initial,attempt,stage,qualified


def journal_summary(raw,initial,io):
    require(digest(raw)==JOURNAL_SHA and 0<len(raw)<=2*1024**2,'fixed_progress_raw_required')
    rows=[json.loads(line) for line in raw.splitlines() if line.strip()];first=rows[0]
    require(first.get('event')=='attempt_started' and first.get('resumed_from_sha256')==initial['sha256']
        and all(first.get(k)==initial[k] for k in ('cursor','updates','committed_exposures')),'original_600_journal_required')
    epoch,index=initial['cursor']['epoch'],initial['cursor']['index'];exposures=initial['committed_exposures'];updates=initial['updates']
    crops=group=0;commits={};attempt=first['attempt_id']
    for row in rows[1:]:
        require(row.get('attempt_id')==attempt,'journal_attempt_changed')
        if row.get('event')=='crop_exposed':
            require(type(row.get('epoch')) is int and type(row.get('index')) is int and row['epoch']==epoch and row['index']==index
                and finite(row.get('loss')),'finite_ordered_crop_required')
            crops+=1;group+=1;exposures+=1;index+=1
            if index==998:epoch+=1;index=0
        elif row.get('event')=='optimizer_committed':
            io.counts(row);require(row['updates']==updates+1 and row['committed_exposures']==exposures
                and row['cursor']=={'epoch':epoch,'index':index} and row.get('group_size')==group and 0<group<=16
                and finite(row.get('mean_loss')),'finite_ordered_optimizer_required')
            updates+=1;group=0;commits[updates]={k:row[k] for k in PROGRESS}
        else:require(False,'unknown_progress_event')
    require(len(rows)==1177 and crops==1107 and updates==669 and group==13
        and commits.get(650)==PROGRESS,'complete_finite_journal_required')
    return {'rows':len(rows),'crop_events':crops,'optimizer_events':len(commits),'last_observed_updates':updates,
        'uncommitted_crop_events':group,'adopted_updates':650,'all_recorded_losses_finite':True,'progress_is_checkpoint':False}


def closure(publication,folder):
    records={};selected={};commits={}
    def keep(path,pin=None):
        raw=publication.raw(path,pin);records[str(Path(path).absolute())]={'sha256':digest(raw),'bytes':len(raw),'value':json.loads(raw)}
        return json.loads(raw)
    names=('latest.checkpoint.json','epoch-10.checkpoint.json','epoch-20.checkpoint.json','epoch-40.checkpoint.json')
    for name in names:
        path=folder/name
        if not path.exists():continue
        item=publication.resolve(path,verify_payload=False);selected[name]=item
        keep(path,item['pointer_sha256']);keep(item['receipt_path'],item['receipt_sha256'])
        next_pin=item['pointer']['commit'];steps=0
        while next_pin is not None:
            steps+=1;require(steps<=128,'bounded_commit_history_required')
            row=keep(folder/next_pin['path'],next_pin['sha256']);require(len(canonical(row))==next_pin['bytes'],'canonical_commit_required')
            require(row['binding_sha256']==fingerprint(publication.binding) and row['publication_source_sha256']==publication.publisher,
                'commit_history_binding_changed')
            publication._recovery_io.counts(row)
            commits[row['generation_id']]=row;next_pin=row['previous_commit']
    require('latest.checkpoint.json' in selected,'published_latest_required')
    return {'records':records,'selected':selected,'commits':commits,'pointer_presence':{name:(folder/name).exists() for name in names}}


def scan(files,publication,initial,train_raw,settings_raw,fit_raw):
    frozen=SELECTED.parent
    for relative,expected in (('train-manifest.json',train_raw),('settings.json',settings_raw),('fit-receipt.json',fit_raw)):
        require(files.raw(frozen/relative,limit=2*1024**2)==expected,'original_input_manifest_changed')
    absent=('failure.json','result.json','training/failure.json','training/numeric-diagnostics.json','training/training-result.json',
        'fit-probe/failure.json','fit-probe/numeric-diagnostics.json')
    require(all(not (frozen/name).exists() and not (frozen/name).is_symlink() for name in absent),'failure_or_unexpected_result_present')
    diagnostic=files.raw(frozen/'training-failure-boundaries.json',limit=65536);value=json.loads(diagnostic)
    require(value.get('primary_forward_exception') is None and value.get('source_audit_exception') is None
        and value.get('diagnostic_error_count')==0 and value.get('original_forward_code_unchanged') is True
        and value.get('original_assets_code_unchanged') is True,'positive_training_failure_present')
    journal=files.raw(SELECTED/'progress.jsonl',JOURNAL_SHA,2*1024**2);summary=journal_summary(journal,initial,publication._recovery_io)
    own=closure(publication,SELECTED);prior=closure(publication,Path(initial['path']).parent.parent)
    current=own['selected']['latest.checkpoint.json'];require(current['pointer_sha256']==POINTER_SHA and current['sha256']==PAYLOAD_SHA
        and current['bytes']==PAYLOAD_BYTES and all(current['receipt'][k]==v for k,v in PROGRESS.items()),'only_published_650_required')
    require(set(own['selected'])=={'latest.checkpoint.json','epoch-10.checkpoint.json'}
        and own['selected']['epoch-10.checkpoint.json']['receipt']['updates']==630
        and own['selected']['epoch-10.checkpoint.json']['receipt']['cursor']=={'epoch':10,'index':0},'named_630_closure_required')
    require(prior['selected']['latest.checkpoint.json']['sha256']==initial['sha256'],'qualified_600_publication_changed')
    return {'metadata':{'stopped':own['records'],'initial600':prior['records']},
        'pointer_presence':{'stopped':own['pointer_presence'],'initial600':prior['pointer_presence']},
        'journal':{'sha256':digest(journal),'bytes':len(journal),**summary},
        'failure_absence':list(absent),'diagnostics_sha256':digest(diagnostic),'selected':current,
        'named630':own['selected']['epoch-10.checkpoint.json'],'initial600':prior['selected']['latest.checkpoint.json']}


def rng_schema(state,torch,initial,io):
    require(type(state) is dict and state.get('schema_version')==1 and state.get('purpose')=='training'
        and state.get('binding')==initial['binding'] and state.get('checkpoint_protocol')==io.PROTOCOL
        and state.get('gradients_pending') is False and all(state.get(k)==v for k,v in PROGRESS.items())
        and fingerprint(state.get('settings'))==initial['settings_sha256']
        and all(type(state.get(k)) is type(v) and state[k]==v for k,v in io.PRECISION.items())
        and type(state.get('model')) is dict and bool(state['model']) and type(state.get('optimizer')) is dict
        and set(state['optimizer'])=={'state','param_groups'} and type(state.get('scaler')) is dict,'internal_training_binding_schema_required')
    python=state.get('python_rng');cuda=state.get('cuda_rng')
    require(type(python) is tuple and len(python)==3 and type(python[0]) is int and python[0]==3
        and type(python[1]) is tuple and len(python[1])==625 and all(type(v) is int and 0<=v<2**32 for v in python[1][:-1])
        and type(python[1][-1]) is int and 0<=python[1][-1]<=624
        and (python[2] is None or type(python[2]) is float and math.isfinite(python[2]))
        and type(cuda) is list and len(cuda)==1,'saved_python_cuda_rng_schema_required')
    rows=[]
    for rng in (state.get('torch_rng'),*cuda):
        require(isinstance(rng,torch.Tensor) and rng.device.type=='cpu' and str(rng.dtype)=='torch.uint8'
            and len(rng.shape)==1 and type(rng.shape[0]) is int and 0<rng.shape[0]<=65536,'saved_rng_cpu_bytes_required')
        raw=bytes(rng.tolist());rows.append({'bytes':len(raw),'sha256':digest(raw)})
    return {'python_state_sha256':fingerprint(python),'torch_state':rows[0],'cuda_saved_states':rows[1:],
        'rng_schema_verified':True,'rng_restored':False,'model_tensor_finiteness_reverified':False,'optimizer_constructed':False,'model_constructed':False}


def prepare():
    """Metadata only. No file-owner authority or checkpoint-byte verification."""
    activation=load(TRAIN_ACTIVATION,'_recovery_fixed_train_activation');core=activation.core_parent()
    require(core.c.digest((PROJECT/TRAIN_CONTRACT[0]).read_bytes())==TRAIN_CONTRACT[1],'frozen_training_contract_changed')
    tc=core.prepare();core.unchanged(tc);mc=tc['mc'];old,initial,attempt,stage,qualified=history(core,tc,mc)
    class MetadataFiles:
        c=mc
        def raw(self,path,expected=None,limit=16384):return mc.bounded_raw(path,expected,limit)
        def checked(self,path,*,directory=False):
            path=Path(path);info=path.lstat()
            require(not path.is_symlink() and not getattr(info,'st_file_attributes',0)&0x400
                and (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink==1),'metadata_plain_path_required')
            return info
        def hash(self,path):raise AssertionError('metadata preparation cannot hash checkpoint bytes')
    publication=tc['io'].Publication(MetadataFiles(),output=SELECTED,readable_folders=[Path(initial['path']).parent.parent],
        binding=initial['binding'],publisher_sha256=tc['registration']['sources']['io']['sha256'],
        registered_publishers={tc['registration']['sources']['io']['sha256'],core.c.MIGRATION['worker'][1]},monitor=None)
    publication._recovery_io=tc['io'];before=scan(publication.files,publication,initial,tc['train_raw'],tc['settings_raw'],tc['fit_receipt_raw'])
    worker=load(TRAIN_WORKER,'_recovery_fixed_metadata_worker');durable=worker.durable_record(before['selected'])
    manifest=mc.parse(mc.bounded_raw(PROJECT/'runtime/environments/dfine-cuda-cp312-v1/installed-runtime-manifest.json',core.c.RUNTIME_SHA,8*1024**2))
    runtime_expected={'manifest_sha256':core.c.RUNTIME_SHA,'actual_all_file_sha256_verified':True,
        'pth_executed':False,'model_imported_by_verifier':False}
    for name,key in (('environment','files'),('base_python','base_python_files')):
        rows=manifest[key];pin=manifest[key+'_sha256']
        require(fingerprint(rows)==pin and all(type(r['bytes']) is int and r['bytes']>=0 for r in rows),'runtime_manifest_inventory_changed')
        runtime_expected[name]={'file_count':len(rows),'bytes':sum(r['bytes'] for r in rows),'inventory_sha256':pin}
    plan={'purpose':'fixed_stopped_windows_650_cpu_recovery_v1','training_run_id':RUN,'runtime_audit_expected':runtime_expected,
        'old_ledger_pin':{'path':str(PROJECT/STOPPED_LEDGER[0]),'sha256':STOPPED_LEDGER[1]},
        'original_failed_attempt':{'path':str(PROJECT/STOPPED_ATTEMPT[0]),'sha256':STOPPED_ATTEMPT[1]},
        'original_gpu_stage':{'path':str(PROJECT/STOPPED_GPU[0]),'sha256':STOPPED_GPU[1]},
        'qualified_prefix':qualified,'initial600':initial,'expected_durable':durable,'snapshot':before,
        'cause_kind':'parent_resource_observation_branch_unknown','positive_resource_cause_observed':False,
        'training_attempt_qualified':False,'original_failure_rewritten':False}
    return {**tc,'core':core,'training_context':tc,'initial_resume':initial,'binding':initial['binding'],
        'plan':plan,'stopped_ledger_bytes':mc.bounded_raw(PROJECT/STOPPED_LEDGER[0],STOPPED_LEDGER[1]),'training_registration':tc['registration']}


def unchanged(context):
    context['core'].unchanged(context['training_context'])
    require(context['mc'].bounded_raw(PROJECT/STOPPED_LEDGER[0],STOPPED_LEDGER[1])==context['stopped_ledger_bytes'],'original_five_row_snapshot_changed')
    for pin in context['registration']['sources'].values():context['mc'].bounded_raw(PROJECT/pin['path'],pin['sha256'],512*1024)


def validate_cpu_publication(report,context):
    """Original completed CONTROL contract at this real CPU profile's root."""
    old=context['core'].c;reg=context['registration'];old.validate_publication(report.get('control_publication'))
    require(report.get('publication_snapshot_excludes_current_report_call') is True,'publication_snapshot_scope_required')
    path=PROJECT/'runtime/dfine-windows-checkpoint-recovery-v1'/report['job_id']/'control-publication-receipt.json'
    require(Path(report['cwd'])==path.parent,'exact_recovery_marker_directory_required')
    value=context['mc'].parse(context['mc'].bounded_raw(path,limit=65536))
    require(type(value.get('schema_version')) is int and value['schema_version']==1
        and value.get('purpose')=='completed_windows_control_report_publication_v1' and value.get('job_id')==report['job_id']
        and value.get('report_sha256')==fingerprint(report) and value.get('parent_source_sha256')==reg['sources']['parent']['sha256']
        and value.get('registration_sha256')==fingerprint(reg) and value.get('cleanup_verified') is True
        and type(value.get('remaining_processes')) is int and value['remaining_processes']==0,'final_control_publication_receipt_required')
    old.validate_publication(value.get('control_publication'));final=value['control_publication'];before=report['control_publication']
    require(final['completed_calls']==before['completed_calls']+1 and final['last_by_kind']['heartbeat']==before['last_by_kind']['heartbeat']
        and final['total_retries']>=before['total_retries'],'final_control_publication_counter_required')
    return fingerprint(value)


def validate_cpu_stage(stage,*,context):
    old=context['core'].c;registration(context['registration']);old.native(stage,gpu=False)
    require(stage.get('role')=='post_exit_cpu_audit' and stage.get('source_registration_sha256')==fingerprint(context['registration'])
        and stage.get('gpu_used') is False and stage.get('gpu_queried') is False and type(stage.get('exit_code')) is int and stage['exit_code']==0
        and stage.get('error_type') is None and not any(k.endswith('_error_type') for k in stage)
        and stage.get('failure.json') is None,'actual_cpu_stage_required')
    body=stage.get('result.json') or {};leaf=body.get('value') or {}
    require(body.get('sha256')==fingerprint(leaf) and body.get('path')==str(Path(stage['cwd'])/'result.json')
        and leaf.get('state')=='windows_stopped_checkpoint_cpu_verified' and leaf.get('plan_sha256')==fingerprint(context['plan'])
        and leaf.get('durable_checkpoint')==context['plan']['expected_durable']
        and leaf.get('snapshot_before')==leaf.get('snapshot_after')==context['plan']['snapshot']
        and leaf.get('payload_deserialized_weights_only_cpu') is True and leaf.get('rng_schema',{}).get('rng_schema_verified') is True
        and leaf.get('payload_sha256_before')==leaf.get('payload_sha256_after')==PAYLOAD_SHA and leaf.get('payload_identity_stable') is True
        and leaf['rng_schema'].get('rng_restored') is False and leaf.get('runtime_before')==leaf.get('runtime_after')
        and leaf.get('inputs_before')==leaf.get('inputs_after') and leaf.get('native_before')==leaf.get('native_after')
        and all(leaf.get(k) is False for k in ('gpu_used','gpu_queried','cuda_context_created','training_started','training_attempt_qualified','rng_restored')),
        'actual_full_cpu_verification_required')
    runtime=leaf.get('runtime_before') or {};binding=context['plan']['initial600']['binding'];inputs=leaf.get('inputs_before') or {}
    require(runtime==context['plan']['runtime_audit_expected'] and runtime.get('manifest_sha256')==old.RUNTIME_SHA
        and runtime.get('actual_all_file_sha256_verified') is True and runtime.get('pth_executed') is False,'positive_whole_runtime_required')
    for name,count in (('environment',20413),('base_python',780)):
        row=runtime.get(name) or {};require(type(row.get('file_count')) is int and row['file_count']==count
            and type(row.get('bytes')) is int and row['bytes']>0 and old.sha(row.get('inventory_sha256')),'positive_runtime_inventory_required')
    require(inputs.get('source_tree_fingerprint')==binding['source_tree_fingerprint'] and inputs.get('weights_sha256')==binding['coco_initial_sha256']
        and inputs.get('train_member_fingerprint')==binding['train_member_fingerprint']
        and inputs.get('settings_sha256')==binding['settings_sha256'] and type(inputs.get('image_count')) is int and inputs['image_count']==542,
        'positive_all_train_inputs_required')
    native=leaf.get('native_before') or {}
    require(all(type(native.get(k)) is type(stage[k]) and native[k]==stage[k] for k in ('pid','owner_sid','process_created_filetime'))
        and native.get('job_memory_max_bytes')==12*1024**3 and native.get('gpu_uuid','missing') is None
        and native.get('cpu_count')==4 and native.get('priority_class')=='BELOW_NORMAL'
        and native.get('cpu_affinity_mask')==stage['controls']['cpu_affinity_mask'],'positive_cpu_native_identity_required')
    schema=leaf['rng_schema'];rows=[schema.get('torch_state'),*(schema.get('cuda_saved_states') or [])]
    require(old.sha(schema.get('python_state_sha256')) and len(rows)==2 and type(schema.get('cuda_saved_states')) is list
        and len(schema['cuda_saved_states'])==1 and all(type(row) is dict and type(row.get('bytes')) is int
            and 0<row['bytes']<=65536 and old.sha(row.get('sha256')) for row in rows),'positive_saved_rng_schema_required')
    old.validate_stage_parent_guard(stage,leaf,context['registration']);validate_cpu_publication(stage,context)
    usage=stage.get('parent_kernel_job_memory') or {}
    require(usage.get('protection_verified') is True and usage.get('native_limits_verified') is True
        and usage.get('host_check_status')=='verified' and usage.get('job_memory_limit_bytes')==12*1024**3
        and usage.get('queried_parent_owned_job_handle') is True and usage.get('child_reported_estimate') is False
        and all(type(usage.get(k)) is int and 0<=usage[k]<=12*1024**3 for k in ('peak_process_commit_bytes','peak_job_commit_bytes'))
        and usage['peak_process_commit_bytes']<=usage['peak_job_commit_bytes']
        and type(usage.get('host_available_ram_bytes')) is int and usage['host_available_ram_bytes']>=4*1024**3
        and finite(usage.get('sample_duration_seconds')) and 0<=usage['sample_duration_seconds']<=5,
        'actual_cpu_kernel_peak_required')
    return leaf
