"""Same-run normal A5 continuation. Default closed; no fresh COCO or new run.

Consumes the actual qualified V6 tip and immutable six-row prefix. One source
registration supports normal chunks/restarts to 2520/39920, with original locks,
full owned CPU audits and current-tip CAS. New failures/unknown cleanup hold.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_training_contract_v8 as c

REGISTRATION=PROJECT/'configs/dfine-windows-training-v8.json'
REGISTRATION_SHA=None
ROOT=PROJECT/'runtime/dfine-windows-training-v2'
QA=PROJECT/'qa-output/dfine-windows-training-v8'


def write(path,value,*,control=None,check_fresh=None):
    if control is not None:
        return control['module'].publish_control(path,value,cwd=control['cwd'],job_id=control['job_id'],
            qa_directory=QA,check_fresh=check_fresh)
    raw=c.canonical(value);temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temporary.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


def publication_evidence(state):
    return {'publisher_sha256':c.FIXED_CONTROL_SOURCES['control_publisher'],
        'budget_seconds':.5,'completed_calls':state['completed'],'failed_calls':state['failed'],
        'total_retries':state['retries'],'maximum_publication_seconds':state['maximum'],
        'retry_winerrors':dict(state['codes']),'last_by_kind':dict(state['last']),
        'sample_values_regenerated':False,'immutable_payload_or_source_modified':False}

def parent_error_diagnostic(error):
    frames=[];tb=error.__traceback__
    allowed={Path(__file__).name,'dfine_windows_parent_guard.py','dfine_windows_control_publish.py','pathlib.py',
        'dfine_windows_resource_observation.py','dfine_windows_local_pilot.py','dfine_backend_owner.py','run-patchcore-local-feature-smoke-v3.py'}
    while tb:
        code=tb.tb_frame.f_code;source=Path(code.co_filename).name;function=code.co_name
        if source in allowed and re.fullmatch(r'[A-Za-z_<>][A-Za-z0-9_<>.]{0,79}',function):
            frames.append({'source':source,'function':function,'line':tb.tb_lineno})
        tb=tb.tb_next
    number=lambda k:getattr(error,k,None) if type(getattr(error,k,None)) is int and 0<=getattr(error,k)<=65535 else None
    return {'errno':number('errno'),'winerror':number('winerror'),'frames':frames[-12:],
        'publication':getattr(error,'publication',None),'raw_message_saved':False}

def parent_kernel_job_memory(child,runtime,cwd,job_id):
    """Query this parent's still-owned Job before closing any Job handles."""
    import ctypes
    c.require(child is not None and bool(child.job),'parent_owned_job_handle_required')
    started=time.monotonic();api=child.api;limits=api.ExtendedLimits()
    api.checked(api.kernel.QueryInformationJobObject(child.job,9,ctypes.byref(limits),ctypes.sizeof(limits),None))
    flags=int(limits.BasicLimitInformation.LimitFlags)
    native_ok=flags&(0x2000|0x100|0x200)==(0x2000|0x100|0x200) and not flags&(0x800|0x1000) and (
        int(limits.ProcessMemoryLimit)==int(limits.JobMemoryLimit)==c.LIMITS['job_memory_max_bytes'])
    value={'purpose':'parent_kernel_owned_job_peak_memory_v1','job_id':job_id,
        'job_memory_limit_bytes':int(limits.JobMemoryLimit),'peak_process_commit_bytes':int(limits.PeakProcessMemoryUsed),
        'peak_job_commit_bytes':int(limits.PeakJobMemoryUsed),'host_available_ram_bytes':None,
        'queried_parent_owned_job_handle':True,'child_reported_estimate':False,'native_limits_verified':bool(native_ok),
        'host_check_status':'unknown','host_error_type':None,'host_error_code':None,'protection_verified':False}
    interruption=None
    try:
        host=runtime.host_resources(cwd);value['host_available_ram_bytes']=host.get('available_ram_bytes')
        runtime.check_host(host);value['host_check_status']='verified'
    except BaseException as failure:
        value['host_check_status']='failed';value['host_error_type']=type(failure).__name__
        code=str(failure) if type(failure) is ValueError else ''
        value['host_error_code']=code if len(code)<=160 and re.fullmatch(r'dfine_windows_[a-z0-9_]+',code) else None
        if isinstance(failure,(KeyboardInterrupt,SystemExit)):interruption=failure
    finished=time.monotonic();value.update(observed_monotonic=finished,sample_duration_seconds=finished-started)
    value['protection_verified']=bool(native_ok and value['host_check_status']=='verified' and 0<=finished-started<=5)
    if interruption is not None:
        interruption.kernel_memory_observation=value
        raise interruption
    return value


def prepare():
    c.require(c.sha(REGISTRATION_SHA),'reviewed_sources_fit_transfer_migration_unregistered')
    mc=c.load(PROJECT/c.MIGRATION['contract'][0],c.MIGRATION['contract'][1],'_windows_train_frozen_metadata')
    raw=mc.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536);registration=c.registration(mc.parse(raw));context=c.prerequisites(registration)
    context.update(registration=registration,mc=mc)
    runtime=c.load(PROJECT/c.RUNTIME_SOURCE,c.RUNTIME_SOURCE_SHA,'_windows_train_native_runtime')
    base_python=runtime.verify_base_python()
    support=c.load(PROJECT/'tools/run-patchcore-local-feature-smoke-v3.py',
        '1006f8afe78b9c8f6cd25a629572f5933281beac8c2d4feedd4667eebc0d272b','_windows_train_common_owner')
    io=c.load(PROJECT/registration['sources']['io']['path'],registration['sources']['io']['sha256'],'_windows_train_registered_io')
    fit=context['fit_report'];fit_root=Path(fit['cwd']);train_raw=mc.bounded_raw(fit_root/'train-manifest.json',limit=2*1024**2)
    settings_raw=mc.bounded_raw(fit_root/'settings.json',mc.SETTINGS_SHA,65536)
    geometry=c.load(PROJECT/'mnc_harness/dfine_training.py',c.GEOMETRY_SHA,'_windows_train_fixed_geometry')
    train=geometry.validate_original_training_manifest(mc.parse(train_raw));geometry.TrainSettings(**mc.parse(settings_raw))
    c.require(train['member_fingerprint']==context['binding']['train_member_fingerprint'],'original_train_members_changed')
    fit_record=fit['fit-probe_fit-probe-receipt.json'];fit_raw=c.canonical(fit_record['value'])
    c.require(c.digest(fit_raw)==fit_record['sha256'],'actual_fit_receipt_raw_changed')
    parent_guard=c.load(PROJECT/c.SOURCES['parent_guard'],c.FIXED_CONTROL_SOURCES['parent_guard'],'_windows_train_parent_guard')
    control_publisher=c.load(PROJECT/c.SOURCES['control_publisher'],c.FIXED_CONTROL_SOURCES['control_publisher'],'_windows_train_control_publisher')
    context.update(runtime=runtime,support=support,io=io,parent_guard=parent_guard,control_publisher=control_publisher,
        train_raw=train_raw,settings_raw=settings_raw,fit_receipt_raw=fit_raw,
        assets_code_pins=fit['manifest.json']['value']['source_pins'])
    worker=c.load(PROJECT/c.SOURCES['worker'],registration['sources']['worker']['sha256'],'_windows_train_bootstrap_metadata')
    context['assets_code_preflight']=worker.verified_assets_code(mc,PROJECT/'runtime/dfine-windows-assets-v1',context['assets_code_pins'])
    context['bootstrap_recovery']=recovery_evidence(context)
    context['memory_profile_recovery']=memory_recovery_evidence(context)
    context['checkpoint_recovery']=c.recovered_checkpoint(registration)
    checkpoint=context['checkpoint_recovery']['proof']['durable_checkpoint']
    c.require(checkpoint['binding']==context['binding'],'recovered_same_binding_required')
    pin=registration['sources']['resource_observation']
    context['resource_observer']=c.load(PROJECT/pin['path'],pin['sha256'],'_fixed_windows_resource_observation')
    context['pilot'],context['backend_owner']=c.pilot_modules(registration)
    reference=context['pilot'].REFERENCE
    retained=mc.parse(mc.bounded_raw(PROJECT/reference['path'],reference['sha256']))
    actual=retained['result.json']['value']['training_result']
    c.require(retained.get('cleanup_verified') is True and retained.get('gpu_cleanup_verified') is True
        and actual.get('peak_reserved_bytes')==reference['train_peak_reserved_bytes'],'retained_train_peak_reference_changed')
    context['historical_prefix']=historical_prefix(context)
    context['pilot_predecessor']=c.pilot_predecessor(registration)
    context['startup_gap_recovery']=startup_gap_recovery_evidence(context)
    return context


def unchanged(context):
    mc=context['mc'];mc.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536)
    for p in context['registration']['sources'].values():mc.bounded_raw(PROJECT/p['path'],p['sha256'],512*1024)
    pin=context['registration']['migration_activation'];mc.bounded_raw(PROJECT/pin['path'],pin['sha256'],512*1024)
    c.require(context['migration_activation'].activation_provenance(context['migration'])==context['migration_context']['activation_provenance'],
        'migration_activation_changed')
    migration=context['migration'];migration.source_pins_unchanged(context['migration_context'])
    c.require(recovery_evidence(context)==context['bootstrap_recovery'],'original_bootstrap_failure_changed')
    c.require(memory_recovery_evidence(context)==context['memory_profile_recovery'],'original_memory_trial_failure_changed')
    c.require(c.recovered_checkpoint(context['registration'])['proof']==context['checkpoint_recovery']['proof'],
        'actual_checkpoint_recovery_changed')
    c.require(historical_prefix(context)==context['historical_prefix'],'historical_five_row_prefix_changed')
    c.require(c.pilot_predecessor(context['registration'])==context['pilot_predecessor'],'immutable_pilot_predecessor_changed')
    c.require(startup_gap_recovery_evidence(context)==context['startup_gap_recovery'],'original_startup_gap_failure_changed')


def startup_gap_recovery_evidence(context):
    """Only the exact retained V7 setup-gap failure; never a generic blocked bypass.

    Uses the immutable seven-row snapshot, not the later growing live ledger.
    The actual current owner/tip must independently pass under both run locks.
    """
    record=c.STARTUP_GAP_RECOVERY;mc=context['mc']
    values={key:mc.parse(mc.bounded_raw(PROJECT/record[key]['path'],record[key]['sha256']))
        for key in ('ledger_snapshot','attempt','gpu_stage','root_RCA')}
    snapshot,attempt,stage,rca=(values[k] for k in ('ledger_snapshot','attempt','gpu_stage','root_RCA'))
    pin=record['activation'];activation=c.load(PROJECT/pin['path'],pin['sha256'],'_v8_fixed_v7_failure_activation')
    previous=activation.core_parent();expected=activation.activation_provenance(previous)
    prior=context['pilot_predecessor'];old=prior['snapshot'];initial=prior['proof']['durable_checkpoint']
    c.require(snapshot.get('anchor')==old['anchor'] and snapshot.get('capability_report')==old['capability_report']
        and snapshot.get('source_recoveries')==old['source_recoveries']
        and type(snapshot.get('attempts')) is list and len(snapshot['attempts'])==7 and snapshot['attempts'][:6]==old['attempts']
        and snapshot.get('state')=='blocked' and snapshot.get('continuation_registration_sha256')==record['original_registration_sha256']
        and all(snapshot.get(k) is None for k in ('active_job_id','active_stage_job_id','active_stage_role')),
        'exact_seven_row_setup_gap_failure_required')
    actual_pin=lambda key:{'path':str(PROJECT/record[key]['path']),'sha256':record[key]['sha256']}
    c.require(snapshot['attempts'][6]=={'report':actual_pin('attempt'),'state':'not_qualified',
        'elapsed_wall_seconds':record['original_elapsed_wall_seconds']}
        and attempt.get('elapsed_wall_seconds')==record['original_elapsed_wall_seconds']
        and attempt.get('state')=='not_qualified' and attempt.get('mode')=='continue_training'
        and attempt.get('training_run_id')==c.RUN and attempt.get('source_registration_sha256')==record['original_registration_sha256']
        and attempt.get('initial_resume')==initial and attempt.get('initial_qualified_report')==prior['report']
        and attempt.get('training_activation_provenance')==expected
        and attempt.get('qualification') is None and attempt.get('audit_stage') is None and attempt.get('audit_report') is None
        and attempt.get('error_type')=='ValueError' and attempt.get('error_code')=='dfine_windows_train_gpu_failure_holds_before_audit'
        and attempt.get('gpu_report')==actual_pin('gpu_stage') and attempt.get('last_stage_cleanup_report')==actual_pin('gpu_stage')
        and attempt.get('reserved_gpu_job_id')==stage.get('job_id')
        and c.canonical({**attempt['gpu_stage'],'training_activation_provenance':expected})==c.canonical(stage),
        'original_failed_setup_cost_raw_provenance_and_tip_required')
    previous.c.native(stage,gpu=True)
    previous.c.validate_stage_publication(stage,json.loads(mc.bounded_raw(previous.REGISTRATION,previous.REGISTRATION_SHA,65536)))
    failure=stage.get('resource_observation_failure') or {};telemetry=stage.get('local_pilot_telemetry') or {}
    baselines=stage.get('baseline_snapshots') or {};first=baselines.get('first',{});second=baselines.get('second',{})
    observed=failure.get('failed_snapshot') or {}
    c.require(stage.get('source_registration_sha256')==record['original_registration_sha256']
        and stage.get('training_activation_provenance')==expected
        and stage.get('error_type')=='ValueError' and stage.get('error_code')=='dfine_windows_train_pilot_gpu_observation_gap'
        and failure.get('phase')=='resource_policy_check'
        and failure.get('exception',{}).get('error_code')=='dfine_windows_train_pilot_gpu_observation_gap'
        and failure.get('snapshot_requeried') is False
        and all(stage.get(key) is None for key in ('result.json','failure.json','training/numeric-diagnostics.json','training/training-result.json'))
        and stage.get('gpu_used','missing') is None
        and c.finite(telemetry.get('maximum_observed_gap_seconds')) and telemetry['maximum_observed_gap_seconds']>5
        and telemetry.get('minimum_sampled_free_mib',0)>=9512
        and first.get('gpu_uuid')==second.get('gpu_uuid')==observed.get('gpu_uuid')==c.GPU
        and c.finite(second.get('observed_monotonic')) and c.finite(observed.get('observed_monotonic'))
        and observed['observed_monotonic']-second['observed_monotonic']==telemetry['maximum_observed_gap_seconds']
        and observed.get('free_mib',0)>=9512,'exact_setup_gap_not_memory_or_new_training_progress_required')
    reservation=attempt.get('backend_owner_reservation') or {};backend=context['backend_owner'];value=backend.validate(reservation.get('value'))
    c.require(reservation.get('sha256')==c.fingerprint(value) and reservation.get('original_two_locks_held') is True
        and value['active']=={'backend':'windows_cuda','attempt_id':attempt['attempt_id'],
            'parent_source_sha256':expected['core_parent']['sha256'],
            'registration_sha256':record['original_registration_sha256']}
        and value['latest']['source_report']==prior['report'] and value['latest']['payload_sha256']==initial['sha256']
        and {k:value['latest'][k] for k in c.RECOVERED}=={k:initial[k] for k in c.RECOVERED},'original_backend_reservation_and_700_required')
    c.require(rca.get('purpose')=='root_V7_startup_gap_actual_failure_and_metadata_timing_RCA_v1'
        and rca.get('actual_failure')==stage['error_code'] and rca.get('fixed_gap_limit_seconds')==5
        and rca.get('same_source_retry_or_history_reset_allowed') is False,'reviewed_exact_setup_gap_RCA_required')
    return {'snapshot':snapshot,'record':json.loads(c.canonical(record)),
        'latest_qualified_report':prior['report'],'durable_checkpoint':initial,
        'original_attempt_qualified':False,'original_failure_rewritten':False,'gpu_used_before_failure_proven':None}


def read_report(pin,context):
    raw=context['mc'].bounded_raw(pin['path'],pin['sha256']);return context['mc'].parse(raw)


def recovery_evidence(context):
    """Immutable failed-attempt proof; it changes neither report nor ledger."""
    mc=context['mc'];record=c.BOOTSTRAP_RECOVERY
    values={key:mc.parse(mc.bounded_raw(PROJECT/pin['path'],pin['sha256'])) for key,pin in record.items()
        if key in ('original_ledger','original_attempt','original_gpu_stage','original_child_failure')}
    old,attempt,stage,leaf=(values[k] for k in ('original_ledger','original_attempt','original_gpu_stage','original_child_failure'))
    c.require(old.get('state')=='blocked' and old.get('active_job_id') is None and old.get('active_stage_job_id') is None
        and old.get('active_stage_role') is None and old.get('capability_report') is None and len(old.get('attempts',[]))==1,
        'exact_previous_bootstrap_hold_required')
    c.require(old['anchor']=={'training_run_id':c.RUN,'original_identity_sha256':c.IDENTITY,
        'original_lab_history':context['original_history'],'migration_report':context['registration']['migration_report'],
        'source_registration_sha256':record['original_registration_sha256'],'runtime_manifest_sha256':c.RUNTIME_SHA},
        'original_history_anchor_changed')
    expected_pin={'path':str(PROJECT/record['original_attempt']['path']),'sha256':record['original_attempt']['sha256']}
    c.require(old['attempts']==[{'report':expected_pin,'state':'not_qualified','elapsed_wall_seconds':record['original_elapsed_wall_seconds']}]
        and attempt.get('elapsed_wall_seconds')==record['original_elapsed_wall_seconds'] and attempt.get('state')=='not_qualified'
        and attempt.get('training_run_id')==c.RUN and attempt.get('initial_resume')==context['initial_resume']
        and attempt.get('source_registration_sha256')==record['original_registration_sha256']
        and attempt.get('error_code')=='dfine_windows_train_gpu_failure_holds_before_audit'
        and attempt.get('qualification') is None and attempt.get('audit_stage') is None,'original_failed_cost_or_progress_changed')
    c.require(attempt.get('gpu_report')=={'path':str(PROJECT/record['original_gpu_stage']['path']),'sha256':record['original_gpu_stage']['sha256']}
        and attempt.get('gpu_stage')==stage and stage.get('source_registration_sha256')==record['original_registration_sha256'],
        'original_gpu_stage_changed')
    pin=c.MEMORY_PROFILE_RECOVERY['original_contract']
    previous_contract=c.load(PROJECT/pin['path'],pin['sha256'],'_previous_eight_gib_contract')
    previous_contract.native(stage,gpu=True)
    c.require(stage.get('exit_code')==1 and stage.get('result.json') is None and stage.get('training/numeric-diagnostics.json') is None
        and stage.get('training/training-result.json') is None and stage.get('failure.json')=={
            'path':str(PROJECT/record['original_child_failure']['path']),'sha256':record['original_child_failure']['sha256'],'value':leaf}
        and leaf=={'error_code':None,'error_type':'ValueError','training_qualified':False},'original_bootstrap_failure_required')
    return json.loads(c.canonical(record))


def memory_recovery_evidence(context):
    mc=context['mc'];record=c.MEMORY_PROFILE_RECOVERY
    values={key:mc.parse(mc.bounded_raw(PROJECT/record[key]['path'],record[key]['sha256']))
        for key in ('original_ledger','original_attempt','original_gpu_stage','original_child_failure')}
    old,attempt,stage,leaf=(values[k] for k in ('original_ledger','original_attempt','original_gpu_stage','original_child_failure'))
    prior=mc.parse(mc.bounded_raw(PROJECT/c.BOOTSTRAP_RECOVERY['original_ledger']['path'],c.BOOTSTRAP_RECOVERY['original_ledger']['sha256']))
    previous_link={'purpose':'registered_windows_bootstrap_source_successor_v1','predecessor':context['bootstrap_recovery'],
        'successor_registration_sha256':record['original_registration_sha256']}
    c.require(old.get('anchor')==prior['anchor'] and old.get('attempts',[])[:1]==prior['attempts']
        and len(old.get('attempts',[]))==2 and old.get('state')=='blocked' and old.get('active_job_id') is None
        and old.get('active_stage_job_id') is None and old.get('active_stage_role') is None
        and old.get('capability_report') is None and old.get('source_recoveries')==[previous_link],
        'exact_previous_memory_failure_hold_required')
    expected_pin={'path':str(PROJECT/record['original_attempt']['path']),'sha256':record['original_attempt']['sha256']}
    c.require(old['attempts'][1]=={'report':expected_pin,'state':'not_qualified','elapsed_wall_seconds':record['original_elapsed_wall_seconds']}
        and attempt.get('elapsed_wall_seconds')==record['original_elapsed_wall_seconds'] and attempt.get('state')=='not_qualified'
        and attempt.get('initial_resume')==context['initial_resume'] and attempt.get('source_registration_sha256')==record['original_registration_sha256']
        and attempt.get('qualification') is None and attempt.get('audit_stage') is None
        and attempt.get('gpu_report')=={'path':str(PROJECT/record['original_gpu_stage']['path']),'sha256':record['original_gpu_stage']['sha256']}
        and attempt.get('gpu_stage')==stage,'previous_memory_failure_cost_and_same_450_required')
    pin=record['original_contract'];previous=c.load(PROJECT/pin['path'],pin['sha256'],'_previous_eight_gib_failure_cleanup')
    previous.native(stage,gpu=True)
    c.require(stage.get('result.json') is None and stage.get('failure.json')=={
        'path':str(PROJECT/record['original_child_failure']['path']),'sha256':record['original_child_failure']['sha256'],'value':leaf}
        and leaf.get('error_type')=='MemoryError' and leaf.get('phase')=='training_forward_loss' and leaf.get('new_committed') is None
        and all(leaf.get('restore_evidence',{}).get(k) is True for k in ('python_rng_equal','torch_rng_equal','cuda_rng_equal'))
        and all(leaf['restore_evidence'].get(k)==context['initial_resume'][k] for k in c.INITIAL),
        'previous_forward_attempt_failure_and_cleanup_required')
    progress=mc.bounded_raw(PROJECT/record['original_progress']['path'],record['original_progress']['sha256'],65536)
    events=[mc.parse(line) for line in progress.splitlines() if line.strip()]
    c.require(len(events)==1 and events[0].get('event')=='attempt_started'
        and all(events[0].get(k)==context['initial_resume'][k] for k in c.INITIAL),'no_unqualified_progress_adopted')
    return json.loads(c.canonical(record))


def historical_prefix(context):
    """Replay old successes with their real V4 sources, without calling its ledger."""
    mc=context['mc'];pin=c.STOP_RECOVERY['original_ledger']
    original=mc.parse(mc.bounded_raw(PROJECT/pin['path'],pin['sha256']))
    path,pin=c.HISTORICAL_ACTIVATION;activation=c.load(PROJECT/path,pin,'_historical_windows_v4_activation')
    historical=activation.prepare();parent=activation.core_parent();old=parent.c
    parent.unchanged(historical);provenance=activation.activation_provenance(parent)
    prior=mc.parse(mc.bounded_raw(PROJECT/c.MEMORY_PROFILE_RECOVERY['original_ledger']['path'],
        c.MEMORY_PROFILE_RECOVERY['original_ledger']['sha256']))
    link={'purpose':'registered_windows_local_memory_profile_successor_v1','predecessor':historical['memory_profile_recovery'],
        'successor_registration_sha256':old.fingerprint(historical['registration'])}
    c.require(original.get('schema_version')==1 and original.get('anchor')==prior['anchor']
        and type(original.get('attempts')) is list and len(original['attempts'])==5
        and original['attempts'][:2]==prior['attempts']
        and original.get('source_recoveries')==[*prior['source_recoveries'],link]
        and original.get('state')=='blocked' and all(original.get(k) is None for k in
            ('active_job_id','active_stage_job_id','active_stage_role')),'fixed_five_row_stopped_history_required')
    resume=historical['initial_resume']
    for index,row in enumerate(original['attempts'][2:4]):
        report=read_report(row['report'],context)
        c.require(report.get('initial_resume')==resume and report.get('elapsed_wall_seconds')==row['elapsed_wall_seconds']
            and c.finite(row['elapsed_wall_seconds']) and row['elapsed_wall_seconds']>0
            and report.get('state')==row['state'] and report.get('training_activation_provenance')==provenance,
            'historical_qualified_cost_and_source_required')
        proof=old.classify(report,registration_value=historical['registration'],initial_resume=resume,io=historical['io'])
        c.require(report.get('qualification')==proof and report.get('mode')==('resume_capability' if index==0 else 'continue_training'),
            'historical_capability_and_normal_chunk_required')
        for role in ('gpu','audit'):
            stage=report[role+'_stage'];stage_pin=report[role+'_report']
            raw=mc.bounded_raw(stage_pin['path'],stage_pin['sha256'])
            c.require(stage_pin['path']==str(parent.QA/(stage['job_id']+'.json'))
                and c.canonical(mc.parse(raw))==c.canonical({**stage,'training_activation_provenance':provenance}),
                'historical_stage_raw_and_activation_required')
        resume=proof['durable_checkpoint']
    stopped=read_report(original['attempts'][4]['report'],context);expected=c.STOP_RECOVERY
    c.require(original['capability_report']==original['attempts'][2]['report']
        and original['attempts'][4]['report']=={'path':str(PROJECT/expected['original_attempt']['path']),
            'sha256':expected['original_attempt']['sha256']}
        and stopped.get('initial_resume')==resume and resume['updates']==600 and resume['committed_exposures']==9510
        and original['attempts'][4]['state']==stopped['state']=='not_qualified'
        and original['attempts'][4]['elapsed_wall_seconds']==stopped['elapsed_wall_seconds']==expected['original_elapsed_wall_seconds'],
        'stopped_from_actual_600_cost_chain_required')
    return original


def checkpoint_recovery_link(context):
    return context['pilot_predecessor']['snapshot']['source_recoveries'][-1]


def qualified_row(context,row,initial,initial_pin):
    report=read_report(row['report'],context)
    c.require(report.get('elapsed_wall_seconds')==row.get('elapsed_wall_seconds') and report.get('state')==row.get('state')
        and c.finite(row.get('elapsed_wall_seconds')) and row['elapsed_wall_seconds']>0
        and report.get('initial_resume')==initial and report.get('initial_qualified_report')==initial_pin
        and report.get('mode')=='continue_training' and report.get('checkpoint_recovery')==checkpoint_recovery_link(context)
        and report.get('normal_continuation_predecessor')==context['registration']['pilot_predecessor']
        and report.get('startup_gap_recovery')==c.startup_recovery_link(context['registration']),
        'same_current_tip_history_and_cost_required')
    expected=context.get('training_activation_provenance')
    c.require(type(expected) is dict and report.get('training_activation_provenance')==expected,'actual_v7_activation_required')
    proof=c.classify(report,registration_value=context['registration'],initial_resume=initial,io=context['io'])
    c.require(proof==report.get('qualification'),'retained_audited_normal_chunk_required')
    for role in ('gpu','audit'):
        stage=report[role+'_stage'];pin=report[role+'_report'];raw=context['mc'].bounded_raw(pin['path'],pin['sha256'])
        c.require(pin['path']==str(QA/(stage['job_id']+'.json'))
            and c.canonical(context['mc'].parse(raw))==c.canonical({**stage,'training_activation_provenance':expected}),
            'actual_v7_stage_raw_and_provenance_required')
    return report


def ledger(context):
    original=context['startup_gap_recovery']['snapshot'];mc=context['mc'];raw=mc.bounded_raw(ROOT/'run.json');value=mc.parse(raw)
    c.require(value.get('schema_version')==1 and value.get('anchor')==original['anchor']
        and type(value.get('attempts')) is list and value['attempts'][:7]==original['attempts']
        and value.get('capability_report')==original['capability_report'],'same_run_seven_row_failed_prefix_required')
    c.require(all(value.get(k) is None for k in ('active_job_id','active_stage_job_id','active_stage_role')),
        'existing_active_owner_requires_audit')
    if len(value['attempts'])==7:
        c.require(c.digest(raw)==c.STARTUP_GAP_RECOVERY['ledger_snapshot']['sha256'],'exact_startup_failure_hold_required')
        return value
    c.require(value.get('state') in ('paused','completed')
        and value.get('source_recoveries')==[*original['source_recoveries'],c.startup_recovery_link(context['registration'])]
        and value.get('continuation_registration_sha256')==c.fingerprint(context['registration']),'existing_failure_hold_no_unchanged_retry')
    prior=context['pilot_predecessor']['proof']['durable_checkpoint'];initial_pin=context['pilot_predecessor']['report']
    for row in value['attempts'][7:]:
        report=qualified_row(context,row,prior,initial_pin)
        prior=report['qualification']['durable_checkpoint'];initial_pin=row['report']
    return value


def prelaunch_admission(context):
    """Read-only admission before reserving any training attempt or child Job."""
    runtime,support=context['runtime'],context['support'];started=time.monotonic()
    value={'purpose':'read_only_local_train_normal_admission_v1',
        'model_execution_attempted':False,'gpu_context_created':False,'training_attempt_reserved':False,
        'policy_changed':True,'policy_sha256':c.fingerprint(c.NORMAL_POLICY),'snapshots':[],'admitted':False,'elapsed_wall_seconds':None}
    for index in range(2):
        host=runtime.host_resources(ROOT);value['host']=host
        try:runtime.check_host(host,admission=True)
        except ValueError as error:
            if str(error) not in ('dfine_windows_host_reserve_low','dfine_windows_disk_reserve_low'):raise
            value.update(reason=str(error),elapsed_wall_seconds=time.monotonic()-started);return value
        snapshot=support.checked_snapshot(support.snapshot());value['snapshots'].append(snapshot)
        if snapshot['free_mib']<context['pilot'].POLICY['admission_free_mib']:
            value.update(reason='dfine_windows_train_pilot_provisional_headroom_unavailable',
                elapsed_wall_seconds=time.monotonic()-started);return value
        if index==0:time.sleep(.1)
    first,second=value['snapshots']
    if first['total_mib']!=second['total_mib']:
        value.update(reason='dfine_windows_train_gpu_baseline_changed_before_reservation',
            elapsed_wall_seconds=time.monotonic()-started);return value
    context['pilot'].admit_baseline(support,first,second)
    value.update(admitted=True,reason=None,elapsed_wall_seconds=time.monotonic()-started)
    return value


def backend_access(context):
    """Only on explicit execution, after the two original locks are held."""
    from mnc_harness.process_runner import _WindowsJob
    handle_owner=_WindowsJob()  # Initializes query APIs, creates no Job/child.
    api=handle_owner.api;sid=api.owner_sid(api.kernel.GetCurrentProcess())
    io=c.load(PROJECT/c.MIGRATION['worker'][0],c.MIGRATION['worker'][1],'_pilot_registry_file_owner_reader')
    return {'expected_sid':sid,'sid_reader':io.owner_sid}


def backend_current(context,initial,access,initial_pin):
    value,pin=context['backend_owner'].require_latest(PROJECT,
        expected_source_report_sha256=initial_pin['sha256'],
        expected_payload_sha256=initial['sha256'],progress={k:initial[k] for k in c.RECOVERED},
        requested_backend='windows_cuda',**access)
    c.require(value['selected_backend']=='windows_cuda' and value['latest']['source_report']==initial_pin,
        'backend_selection_or_current_report_changed')
    return value,pin


def reserve_backend(context,initial,access,attempt,initial_pin):
    value,pin=backend_current(context,initial,access,initial_pin)
    value=json.loads(c.canonical(value));value.update(revision=value['revision']+1,previous_sha256=pin,
        active={'backend':'windows_cuda','attempt_id':attempt,
            'parent_source_sha256':context['registration']['sources']['parent']['sha256'],
            'registration_sha256':c.fingerprint(context['registration'])})
    value,newpin=context['backend_owner'].compare_exchange(PROJECT,pin,value,locks_held=True,**access)
    return {'value':value,'sha256':newpin,'original_two_locks_held':True}


def finish_backend(context,access,reservation,report,report_pin,*,cleanup_verified):
    # Unknown ownership remains active, even if reporting succeeded.
    if cleanup_verified is not True:return
    value,pin=context['backend_owner'].read(PROJECT,**access)
    c.require(value==reservation['value'] and pin==reservation['sha256'],'backend_owner_changed_during_pilot')
    value=json.loads(c.canonical(value));value.update(revision=value['revision']+1,previous_sha256=pin,active=None)
    if report.get('qualification') is not None:
        durable=report['qualification']['durable_checkpoint']
        value['latest']={'source_report':report_pin,'payload_sha256':durable['sha256'],
            **{k:durable[k] for k in c.RECOVERED},'scope':context['backend_owner'].SCOPE}
    context['backend_owner'].compare_exchange(PROJECT,pin,value,locks_held=True,cleanup_verified=True,**access)


def latest_from_ledger(context,state):
    if len(state['attempts'])==7:
        return context['pilot_predecessor']['proof']['durable_checkpoint'],context['pilot_predecessor']['report']
    row=state['attempts'][-1];report=read_report(row['report'],context)
    return report['qualification']['durable_checkpoint'],row['report']


def reconcile_backend_completion(context,state,access):
    """Exactly one CAS after a fully qualified retained row; never rerun ML."""
    c.require(c.canonical(state)==c.canonical(ledger(context)),'retained_ledger_required_for_backend_reconciliation')
    registry=context['backend_owner'];current,pin=registry.read(PROJECT,**access)
    durable,report_pin=latest_from_ledger(context,state)
    if current['active'] is None:
        backend_current(context,durable,access,report_pin);return False
    c.require(len(state['attempts'])>7,'unknown_active_owner_requires_audit')
    report=read_report(report_pin,context);reservation=report['backend_owner_reservation']
    c.require(current==reservation['value'] and pin==reservation['sha256']
        and current['active']=={'backend':'windows_cuda','attempt_id':report['attempt_id'],
            'parent_source_sha256':context['registration']['sources']['parent']['sha256'],
            'registration_sha256':c.fingerprint(context['registration'])},'unknown_active_owner_requires_audit')
    # ledger() already replayed qualification, actual GPU/CPU stages, complete
    # native/control cleanup and both raw source-provenance chains.
    finish_backend(context,access,reservation,report,report_pin,cleanup_verified=True)
    backend_current(context,durable,access,report_pin);return True


def completion_handoff(context,state):
    durable,pin=latest_from_ledger(context,state)
    c.require(state['state']=='completed' and durable['updates']==2520 and durable['committed_exposures']==39920
        and durable['cursor']=={'epoch':40,'index':0},'actual_complete_handoff_required')
    return {'training_report':pin,'durable_checkpoint':durable,'source_registration_sha256':c.fingerprint(context['registration']),
        'required_DEV_scope':'all175_then_common_clean157_unchanged_c1','DEV_started':False,
        'performance_qualified':False,'confidence':None}


def own_stage(context,manifest,*,gpu,job_id):
    """One own suspended Job and continuous native/host/GPU proof. No other kill."""
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness import local_gpu_job as members
    from uuid import UUID
    c.require(type(job_id) is str and str(UUID(job_id))==job_id,'pre_reserved_stage_uuid_required')
    job=job_id;cwd=ROOT/job;cwd.mkdir();path=QA/(job+'.json');started=time.monotonic();child=None;history={};error=None;interruption=None;sampler=None
    runtime,support,mc=context['runtime'],context['support'],context['mc']
    result={'job_id':job,'cwd':str(cwd),'execution_attempted':False,'cleanup_verified':None,'gpu_cleanup_verified':None,
        'gpu_used':None if gpu else False,'gpu_queried':False,'role':manifest['role'],'state':'preparing',
        'source_registration_sha256':c.fingerprint(context['registration'])}
    telemetry=context['pilot'].Telemetry() if gpu else None;next_health=0.
    publication={'completed':0,'failed':0,'retries':0,'maximum':0.,'codes':{},'last':{}}
    live=False
    def fresh():
        if live and sampler is not None:sampler.assert_fresh()
        else:runtime.check_host(runtime.host_resources(cwd))
    def emit(target,value):
        if target==path:
            value={**value,'control_publication':publication_evidence(publication),
                'publication_snapshot_excludes_current_report_call':True}
        try:
            evidence=write(target,value,control={'module':context['control_publisher'],'cwd':cwd,'job_id':job},check_fresh=fresh)
        except BaseException:
            publication['failed']+=1;raise
        publication['completed']+=1;publication['retries']+=evidence['retries']
        publication['maximum']=max(publication['maximum'],evidence['elapsed_seconds'])
        for code in evidence['retry_winerrors']:publication['codes'][str(code)]=publication['codes'].get(str(code),0)+1
        publication['last'][evidence['kind']]=evidence
        return evidence
    def observe():
        if sampler is not None:members.remember_members(history,tuple(sampler.observed_members.values()))
        current=members.observe_job_members(child);members.remember_members(history,current)
        result['observed_owned_members']=[v.value() for _,v in sorted(history.items())];emit(path,result);return current
    emit(path,result)
    try:
        runtime.check_host(runtime.host_resources(cwd),admission=True);unchanged(context)
        for name,raw in [('train-manifest.json',context['train_raw']),('settings.json',context['settings_raw']),('fit-receipt.json',context['fit_receipt_raw'])]:
            with (cwd/name).open('xb') as stream:stream.write(raw)
        manifest={**manifest,'source_registration':context['registration'],'source_registration_sha256':c.fingerprint(context['registration']),
            'binding':context['binding'],'assets_code_pins':context['assets_code_pins'],'fit_receipt_sha256':c.digest(context['fit_receipt_raw'])}
        child=_WindowsJob();env=support.environment(cwd)
        if not gpu:env['CUDA_VISIBLE_DEVICES']=''
        worker=PROJECT/context['registration']['sources']['worker']['path'];base_python=runtime.verify_base_python();python=Path(base_python['path'])
        args=[str(python),'-I','-S','-B',str(worker),'--execute','--manifest',str(cwd/'manifest.json'),
            '--contract-sha256',context['registration']['sources']['contract']['sha256']]
        child.start(args,env,cwd,12288);result.update(child.evidence);controls=support.own_controls(child);result['controls']=controls
        c.require(child.evidence['pid'] in {m.pid for m in observe()},'suspended_owned_leader_missing')
        owner={k:child.evidence[k] for k in ('pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed')}
        owner.update(job_id=job,gpu_uuid=c.GPU if gpu else None,job_memory_max_bytes=c.LIMITS['job_memory_max_bytes'],
            cpu_affinity_mask=controls['cpu_affinity_mask'],priority_class_value=controls['priority_class_value'])
        guard=context['parent_guard']
        header=guard.make_header(job_id=job,cwd=cwd,owner=owner,parent_identity=guard.current_identity(child.api),
            parent_source_sha256=context['registration']['sources']['parent']['sha256'],
            registration_sha256=c.fingerprint(context['registration']),controls=controls)
        manifest['parent_guard']=header
        write(cwd/'owner-context.json',owner);write(cwd/'manifest.json',manifest);unchanged(context)
        setup_done=time.monotonic()
        if gpu:result['suspended_setup']={'purpose':'fresh_gpu_baseline_after_suspended_source_setup_v1',
            'heavy_source_revalidation_completed_monotonic':setup_done,'child_suspended_through_source_revalidation':True,
            'native_controls_verified_before_gpu_baseline':False,'telemetry_reset_after_resume':False}
        result['invocation']={'arguments':args,'manifest_sha256':c.fingerprint(manifest)}
        runtime.check_host(runtime.host_resources(cwd),admission=True)
        sampler=guard.ParentSampler(child,runtime,members,header,cwd,emit);sampler.sample();live=True;result['parent_guard']=sampler.evidence()
        result['job_memory_max_bytes']=sampler.latest['native_controls']['job_memory_max_bytes']
        if gpu:
            result['suspended_setup']['native_controls_verified_before_gpu_baseline']=True
            initial_health=context['pilot'].query_display_health();sampler.assert_fresh()
            result['local_display_health']={'baseline':initial_health,'last':initial_health,'display_stability_verified':False}
            first=support.checked_snapshot(support.snapshot());result['gpu_queried']=True;sampler.assert_fresh()
            time.sleep(.1);runtime.check_host(runtime.host_resources(cwd),admission=True);sampler.assert_fresh()
            second=support.checked_snapshot(support.snapshot());sampler.assert_fresh()
            result['baseline']=context['pilot'].admit_baseline(support,first,second)
            result['baseline_snapshots']={'first':first,'second':second}
            telemetry.record(first,result['baseline'],[]);telemetry.record(second,result['baseline'],[])
            result['local_pilot_telemetry']=telemetry.evidence()
        result['execution_attempted']=True;emit(path,result);sampler.assert_fresh()
        if gpu:result['suspended_setup']['resume_requested_monotonic']=time.monotonic()
        child.resume()
        if gpu:result['suspended_setup']['resume_completed_monotonic']=time.monotonic()
        result['state']='running';emit(path,result)
        deadline=time.monotonic()+(c.NORMAL_POLICY['gpu_hard_deadline_seconds'] if gpu else 900)
        while True:
            sampler.assert_fresh()
            code=child.poll()
            if code is not None:sampler.assert_fresh(final=True);result['exit_code']=code;break
            if time.monotonic()>=deadline:raise ValueError('dfine_windows_train_owned_stage_timeout')
            sampler.sample();result['parent_guard']=sampler.evidence();observe();sampler.assert_fresh()
            if gpu:
                context['pilot'].observe_resources(support,baseline=result['baseline'],observe=observe,telemetry=telemetry,
                    record=lambda value:result.update(resource_observation_failure=value))
                result['local_pilot_telemetry']=telemetry.evidence()
                if time.monotonic()>=next_health:
                    health=context['pilot'].query_display_health();result['local_display_health']['last']=health
                    context['pilot'].check_display_health(result['local_display_health']['baseline'],health)
                    next_health=time.monotonic()+5
            sampler.assert_fresh();result['resource_monitor']={'checks':sampler.checks,'max_gap_seconds':sampler.max_gap}
            for name in ('result.json','failure.json','training/numeric-diagnostics.json','training/training-result.json','training-failure-boundaries.json'):
                p=cwd/name
                if p.exists():c.require(p.stat().st_size<=1024**2,'bounded_output_required')
            time.sleep(.1)
        c.require(type(code) is int and (code in (0,75) if gpu else code==0),'owned_stage_failed')
    except BaseException as failure:
        error=failure;result['error_type']=type(failure).__name__;result['parent_error_diagnostic']=parent_error_diagnostic(failure)
        text=str(failure) if type(failure) is ValueError else ''
        result['error_code']=text if len(text)<=160 and re.fullmatch(r'(dfine_windows_train_|local_smoke_)[a-z0-9_]+',text) else None
        if isinstance(failure,(KeyboardInterrupt,SystemExit)):interruption=failure
    finally:
        if sampler is not None:
            result['parent_guard']=sampler.evidence()
            result['resource_monitor']={'checks':sampler.checks,'max_gap_seconds':sampler.max_gap}
        try:
            if child is not None and child.job:observe()
        except BaseException as failure:result['final_member_observation_error_type']=type(failure).__name__
        try:
            if child is not None and child.job:
                result['parent_kernel_job_memory']=parent_kernel_job_memory(child,runtime,cwd,job)
                if result['parent_kernel_job_memory']['protection_verified'] is not True and result.get('error_type') is None:
                    result.update(error_type='ValueError',error_code='dfine_windows_train_parent_kernel_memory_host_protection_failed')
                if sampler is not None:sampler.assert_fresh(final=True)
        except BaseException as failure:
            result['parent_kernel_job_memory_error_type']=type(failure).__name__
            if type(getattr(failure,'kernel_memory_observation',None)) is dict:
                result['parent_kernel_job_memory']=failure.kernel_memory_observation
            if isinstance(failure,(KeyboardInterrupt,SystemExit)) and interruption is None:interruption=failure
        try:result.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
        except BaseException as failure:result.update(cleanup_verified=False,cleanup_error_type=type(failure).__name__)
        # cleanup() always closes this owner's Job handles, including failure.
        # Retained reporting uses fresh actual host observations after cleanup.
        live=False
        if gpu:
            try:
                last_gpu=support.checked_snapshot(support.snapshot());absent=members.absence_for_all_observed(last_gpu['process_ids'],history) if history else child is None
                result.update(gpu_cleanup_verified=absent,post_gpu_all_owned_members_absent=absent,post_gpu_snapshot=last_gpu)
                if telemetry is not None and result.get('baseline') is not None:
                    telemetry.record(last_gpu,result['baseline'],[])
                    result['local_pilot_telemetry']=telemetry.evidence()
            except BaseException as failure:result['post_gpu_error_type']=type(failure).__name__
        for name in ('result.json','failure.json','training/numeric-diagnostics.json','training/training-result.json','training-failure-boundaries.json'):
            try:
                p=cwd/name;result[name]=None
                if p.exists():
                    raw=mc.bounded_raw(p,limit=1024**2);result[name]={'path':str(p),'sha256':c.digest(raw),'value':mc.parse(raw)}
            except BaseException as failure:result[name+'_readback_error_type']=type(failure).__name__
        if gpu and result.get('result.json') is not None:
            result['gpu_used']=result['result.json']['value'].get('gpu_used')
        result['elapsed_wall_seconds']=time.monotonic()-started;result['state']='owned_stage_ended'
        try:
            emit(path,result)
            # Qualifiers require proof that the final report returned within the
            # publication budget; publishing bytes before a late error is insufficient.
            raw=mc.bounded_raw(path)
            receipt={'schema_version':1,'purpose':'completed_windows_control_report_publication_v1','job_id':job,
                'report_sha256':c.digest(raw),'parent_source_sha256':context['registration']['sources']['parent']['sha256'],
                'registration_sha256':c.fingerprint(context['registration']),'cleanup_verified':result.get('cleanup_verified'),
                'remaining_processes':result.get('remaining_processes'),'control_publication':publication_evidence(publication)}
            with (cwd/'control-publication-receipt.json').open('xb') as stream:
                stream.write(c.canonical(receipt));stream.flush();os.fsync(stream.fileno())
        except BaseException as publication_error:
            # A separate immutable diagnostic preserves cleanup/cost if the
            # CONTROL target itself could not publish. It grants no qualification.
            retained={**result,'control_publication':publication_evidence(publication),
                'final_publication_error_type':type(publication_error).__name__,
                'parent_error_diagnostic':parent_error_diagnostic(publication_error),'qualification_granted':False}
            try:
                with (cwd/'stage-ended-unpublished.json').open('xb') as stream:
                    stream.write(c.canonical(retained));stream.flush();os.fsync(stream.fileno())
            except Exception:pass
            raise
    if interruption is not None:raise interruption
    # emit accounts the final publication only after its bytes were committed.
    # Return exactly those retained bytes, whose summary is explicitly prior calls.
    raw=mc.bounded_raw(path)
    return mc.parse(raw),{'path':str(path),'sha256':c.digest(raw)}


def execute(continuous=False):
    context=prepare();c.require(os.name=='nt','windows_required')
    with context['migration'].same_lab_run_lock(),context['support'].execution_lock():
        context=prepare();unchanged(context);ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        state=ledger(context)
        access=backend_access(context);reconcile_backend_completion(context,state,access)
        if state['state']=='completed':return {'state':'already_completed','training_run_id':c.RUN,'new_execution':False,
            'handoff':completion_handoff(context,state)}
        c.require(state.get('capability_report') is not None,'actual_resume_capability_required_before_full_training')
        initial,initial_pin=latest_from_ledger(context,state)
        while True:
            admission=prelaunch_admission(context)
            if admission['admitted'] is not True:
                path=QA/('resource-admission-'+str(uuid4())+'.json');write(path,admission)
                return {'state':'waiting_resources','training_run_id':c.RUN,'new_execution':False,
                    'training_attempt_reserved':False,'model_execution_attempted':False,'next_poll_seconds':60,
                    'admission_report':{'path':str(path),'sha256':c.digest(context['mc'].bounded_raw(path))},
                    'reason':admission['reason'],'prior_cost_and_ledger_preserved':True}
            mode='continue_training'
            attempt=str(uuid4());report_path=QA/(attempt+'-attempt.json')
            reservation=reserve_backend(context,initial,access,attempt,initial_pin)
            if len(state['attempts'])==7:
                state['source_recoveries']=[*state['source_recoveries'],c.startup_recovery_link(context['registration'])]
            state.update(active_job_id=attempt,state='active',continuation_registration_sha256=c.fingerprint(context['registration']));write(ROOT/'run.json',state)
            report={'schema_version':1,'attempt_id':attempt,'training_run_id':c.RUN,'mode':mode,'initial_resume':initial,
                'source_registration_sha256':c.fingerprint(context['registration']),'original_lab_history':context['original_history'],
                'bootstrap_recovery':context['bootstrap_recovery'],'memory_profile_recovery':context['memory_profile_recovery'],
                'checkpoint_recovery':checkpoint_recovery_link(context),
                'prelaunch_resource_admission':admission,'backend_owner_reservation':reservation,
                'initial_qualified_report':initial_pin,'normal_policy_sha256':c.fingerprint(c.NORMAL_POLICY),
                'normal_continuation_predecessor':context['registration']['pilot_predecessor'],
                'startup_gap_recovery':c.startup_recovery_link(context['registration']),
                'confidence':None,'state':'not_qualified'};started=time.monotonic()
            try:
                gpu_job=str(uuid4());report['reserved_gpu_job_id']=gpu_job;state.update(active_stage_job_id=gpu_job,active_stage_role='train_gpu')
                write(report_path,report);write(ROOT/'run.json',state)
                manifest={'role':'train_gpu','mode':mode,'resume':initial,
                    'soft_deadline_monotonic':time.monotonic()+c.NORMAL_POLICY['gpu_soft_deadline_seconds']}
                gpu,gpu_pin=own_stage(context,manifest,gpu=True,job_id=gpu_job);report.update(gpu_stage=gpu,gpu_report=gpu_pin)
                c.native(gpu,gpu=True)
                c.require(gpu.get('error_type') is None and gpu.get('failure.json') is None and gpu.get('result.json') is not None,'gpu_failure_holds_before_audit')
                selected=str(Path(gpu['cwd'])/'training')
                audit_job=str(uuid4());report['reserved_audit_job_id']=audit_job;state.update(active_stage_job_id=audit_job,active_stage_role='post_exit_cpu_audit')
                write(report_path,report);write(ROOT/'run.json',state)
                audit,audit_pin=own_stage(context,{'role':'post_exit_cpu_audit','mode':mode,'resume':initial,'selected_output':selected,
                    'gpu_stage_externally_cleaned':True,'gpu_stage_job_id':gpu['job_id']},gpu=False,job_id=audit_job)
                report.update(audit_stage=audit,audit_report=audit_pin);unchanged(context)
                report.update(source_pins_unchanged=True,original_ledger_unchanged=True)
                proof=c.classify(report,registration_value=context['registration'],initial_resume=initial,io=context['io'])
                report.update(qualification=proof,state=proof['state'])
            except BaseException as error:
                text=str(error) if type(error) is ValueError else ''
                report.update(error_type=type(error).__name__,error_code=text if len(text)<=160 and
                    re.fullmatch(r'(dfine_windows_train_|local_smoke_)[a-z0-9_]+',text) else None)
                state['state']='blocked'
                if isinstance(error,(KeyboardInterrupt,SystemExit)):
                    report['interrupted']=True
            finally:
                # A parent interruption can happen after the stage wrote actual
                # cleanup but before returning. Re-read only that reserved UUID;
                # missing/unknown evidence keeps ownership active and held.
                stage_job=state.get('active_stage_job_id');stage_clean=False
                if stage_job is not None:
                    try:
                        raw=context['mc'].bounded_raw(QA/(stage_job+'.json'));observed=context['mc'].parse(raw)
                        c.native(observed,gpu=state['active_stage_role']=='train_gpu');stage_clean=True
                        report['last_stage_cleanup_report']={'path':str(QA/(stage_job+'.json')),'sha256':c.digest(raw)}
                    except BaseException as read_error:report['last_stage_cleanup_error_type']=type(read_error).__name__
                report['elapsed_wall_seconds']=time.monotonic()-started;write(report_path,report)
                pin={'path':str(report_path),'sha256':c.digest(context['mc'].bounded_raw(report_path))}
                state['attempts'].append({'report':pin,'state':report['state'],'elapsed_wall_seconds':report['elapsed_wall_seconds']})
                if stage_clean:state.update(active_job_id=None,active_stage_job_id=None,active_stage_role=None)
                if 'qualification' in report:
                    state['state']='completed' if report['qualification']['training_completed'] else 'paused'
                write(ROOT/'run.json',state)
                finish_backend(context,access,reservation,report,pin,cleanup_verified=stage_clean)
            if state['state']=='blocked' or not continuous or state['state']=='completed':
                return {'state':state['state'],'training_run_id':c.RUN,'report':pin,'new_execution':True,'performance_qualified':False,
                    'confidence':None,**({'handoff':completion_handoff(context,state)} if state['state']=='completed' else {})}
            initial=report['qualification']['durable_checkpoint'];initial_pin=pin


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--continue-until-complete',action='store_true');a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    try:value=execute(a.continue_until_complete)
    except BaseException as error:
        print(json.dumps({'state':'not_started_or_held','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and re.fullmatch(r'dfine_windows_train_[a-z0-9_]+',str(error)) else None,
            'parent_error_diagnostic':parent_error_diagnostic(error)}));return 2
    print(json.dumps(value));return 0 if value['state'] in ('paused','completed','already_completed','waiting_resources','pilot_already_finished') else 2


if __name__=='__main__':raise SystemExit(main())
