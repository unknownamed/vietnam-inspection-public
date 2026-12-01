"""Same-run normal continuation after the actual qualified V6 pilot tip.

No ML imports. Immutable original five-row and V6 six-row history are retained;
new normal rows advance the exact current tip through owned GPU and CPU proof.
Unregistered pilot/policy evidence and new failed attempts remain closed.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from types import ModuleType
from uuid import UUID

PROJECT=Path(__file__).resolve().parents[1]
RUN='00000000-0000-4000-8000-9b15371571e9'
IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
A5_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
GEOMETRY_SHA='410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
MIGRATION={'contract':('mnc_harness/dfine_windows_checkpoint_migration_v5.py','66cd12f27bd75b8962a938d47beaad3494f4521eccab6f5f2d8a5512f3a6afc1'),
    'worker':('tools/migrate-dfine-windows-checkpoint-v5.py','be2b8555b42f7b684dc7598281a18b2c0bc515b6d9d06571c3363453e60fc3c6'),
    'parent':('tools/run-dfine-windows-checkpoint-migration-v5.py','546e582655439d86ddc4d528aeb288de7f401bc64919515d98d2ecab31d6dc2d')}
ACTIVATION='tools/run-dfine-windows-checkpoint-migration-activated-v5.py'
RUNTIME_SHA='4054c1e7a00ad657b4cad27fb3e4a7afcac9f9e0a383fcedf2272a9ba24f18a2'
RUNTIME_SOURCE='profiles/dfine-windows-training-v4/mnc_harness/dfine_windows_runtime.py'
RUNTIME_SOURCE_SHA='a2326f8767dbbdd55622e9e83f3acd646317c1cb872c1265e64fe5caf8f94c64'
DIAGNOSTICS_SHA='126fe419cead08d4cda4d11ad7b4439174fb4cbeb90ff10ad16b67dd7c2c781b'
GPU='GPU-00000000-0000-4000-8000-755f55d0b2f8'
PROTOCOL='immutable_generation_commit_pointer_v1'
SOURCES={'contract':'mnc_harness/dfine_windows_training_contract_v8.py','io':'mnc_harness/dfine_windows_training_io.py',
    'worker':'mnc_harness/adapters/dfine_windows_training_worker_v8.py','parent':'tools/run-dfine-windows-training-v8.py',
    'parent_guard':'profiles/dfine-windows-training-v4/mnc_harness/dfine_windows_parent_guard.py',
    'runtime':RUNTIME_SOURCE,'diagnostics':'mnc_harness/dfine_windows_training_diagnostics.py',
    'control_publisher':'mnc_harness/dfine_windows_control_publish.py',
    'resource_observation':'mnc_harness/dfine_windows_resource_observation.py',
    'local_pilot':'mnc_harness/dfine_windows_local_pilot.py','backend_owner':'mnc_harness/dfine_backend_owner.py'}
RESOURCE_OBSERVATION_SHA='0108add2ea677cc30caefea91301c2ebc678653d3b7bc7eb618e5a5992fdaec8'
LOCAL_PILOT_SHA='ea6813496fa084efc475cf96bd18085cedc0155a7bc863b4e0493a8f36224f14'
BACKEND_OWNER_SHA='8130fbd879eacc00d6491986e02c03b4dfd600ce20b350f40c6daf5e0db012a1'
PILOT_ACTIVATION=('tools/run-dfine-windows-training-activated-v6.py',
    '6b1783d8b4f7d4109f1edccca914ad12f6538c45075b242d8272b80d99b33e4c')
NORMAL_POLICY={'schema_version':1,'purpose':'same_run_windows_normal_continuation_v7',
    'admission_free_mib':9512,'live_free_floor_mib':4096,'allocator_max_bytes':6*1024**3,
    'job_memory_max_bytes':12*1024**3,'host_admission_min_bytes':16*1024**3,'host_live_min_bytes':4*1024**3,
    'cpu_count':4,'monitor_max_gap_seconds':5,'gpu_soft_deadline_seconds':1620,'gpu_hard_deadline_seconds':1800,
    'initial_minimum_updates_exclusive':650,'final_updates':2520,'final_committed_exposures':39920,
    'whole_training_safety_qualified':False,'display_stability_claimed':False,'memory_floor_reduced':False}
NORMAL_MEASUREMENT='normal_train_startup_and_training_peak_measurement_v1'

STARTUP_GAP_RECOVERY={'purpose':'reviewed_suspended_setup_gpu_baseline_ordering_recovery_v1',
    'activation':{'path':'tools/run-dfine-windows-training-activated-v7.py','sha256':'ce3729f91c59af28699f2754196b6fc7b83c2d8594ddcf3aaae543e9c9cadd85'},
    'ledger_snapshot':{'path':'qa-output/dfine-windows-training-v7/closed-seven-row-failed-ledger.json','sha256':'0fbaa3ad64857669ba03ca0a7c7f8110765305dc5bccf0214c04cb5a13b6058c'},
    'attempt':{'path':'qa-output/dfine-windows-training-v7/00000000-0000-4000-8000-364913b18c1b-attempt.json','sha256':'d2584e315913b67e3bc2281ae880f1a8f105f3a8a7378350cb0cf540be36948b'},
    'gpu_stage':{'path':'qa-output/dfine-windows-training-v7/00000000-0000-4000-8000-b32f9adf934b.json','sha256':'f2cee8b27e579428a730c6a50c633c7545404598eb7aacf1d49c0baa530668cb'},
    'root_RCA':{'path':'qa-output/dfine-windows-training-v7/00000000-0000-4000-8000-364913b18c1b-root-startup-gap-RCA.json','sha256':'645dc6cc1d5d182f3620160888578c60b0f70fe76539d38fabe743258609e533'},
    'original_elapsed_wall_seconds':12.28100000001723,'original_registration_sha256':'7793fb3934882caaf42abf20c1211e2e88825c328194281b13b7f23ade1520d4',
    'original_failure_rewritten':False,'gpu_use_before_failure_proven':None,'monitor_gap_limit_seconds':5,
    'memory_floor_changed':False,'model_math_or_rng_changed':False}


def startup_recovery_link(v):
    return {'purpose':'same_run_suspended_setup_ordering_successor_v1','predecessor':STARTUP_GAP_RECOVERY,
        'successor_registration_sha256':fingerprint(v)}

RECOVERY_SOURCES={'contract':('mnc_harness/dfine_windows_checkpoint_recovery_v1.py',
    '014cd5db2198f0afc52f95ac1861a8c23bb04a1341c6f7de00e4fa2bce53e3fd'),
    'worker':('tools/verify-dfine-windows-checkpoint-recovery-v1.py',
    '6b26973b9bf7290ee16b3838c7fd54a5245c2d1ed9bf7a47857b7ab53eed5255'),
    'parent':('tools/run-dfine-windows-checkpoint-recovery-v1.py',
    '9502df3fee1dcd7fd95561823fc02299827d430bee2ec1f382cc57bdfedc2e1c')}
STOP_RECOVERY={'original_ledger':{'path':'qa-output/dfine-windows-training-v4-ef4be-pre-recovery-run.json',
    'sha256':'a020958c0a9ccbc1c072ab1af00f702962a0459ee945678927e552e707e53ba9'},
    'original_attempt':{'path':'qa-output/dfine-windows-training-v4/00000000-0000-4000-8000-d34b66cde0bd-attempt.json',
    'sha256':'9e51e3c732fc9210f3951897912b316a92546c1ddda0a692c5caa5bb8c82882b'},
    'original_gpu_stage':{'path':'qa-output/dfine-windows-training-v4/00000000-0000-4000-8000-ae5563a9789a.json',
    'sha256':'aec9067abbde059e37c8c14b64dac07029d9719e107a2a1a90a74866cd2e05ea'},
    'original_elapsed_wall_seconds':773.765000000014,'original_attempt_qualified':False,
    'cause_kind':'monitor_or_snapshot_value_error_exact_branch_unretained',
    'positive_resource_cause_proven':False,'original_failure_rewritten':False}
RECOVERED={'cursor':{'epoch':10,'index':320},'updates':650,'committed_exposures':10300}
HISTORICAL_ACTIVATION=('tools/run-dfine-windows-training-activated-v4.py',
    'cbd45ac60f290b01da04ad8ecf52f3e46c888857ae6a91324ea2867605529ec8')
FIXED_CONTROL_SOURCES={'parent_guard':'2343918a3a919e22e99fed3c9054f48bc541e47619e21a15154872590f3575cc',
    'control_publisher':'df21c0e424fdbc98373668faab6765b356ba0b99aa93bea530e404b142135aae'}
INITIAL={'cursor':{'epoch':7,'index':144},'updates':450,'committed_exposures':7130}
CAPABILITY={'cursor':{'epoch':7,'index':160},'updates':451,'committed_exposures':7146}
BOOTSTRAP_RECOVERY={'purpose':'reviewed_registered_empty_package_bootstrap_recovery_v1',
    'original_ledger':{'path':'qa-output/dfine-windows-training-v3-predecessor-run.json','sha256':'77c56c84f7a9b9ca9d86a30e4f8c3fd59c96050e8685a3f8b2eafdff21bda37e'},
    'original_attempt':{'path':'qa-output/dfine-windows-training-v2/00000000-0000-4000-8000-e29b39279554-attempt.json','sha256':'2d4289cf7b275f5bda2aada4778ddff5bdcdf0d5e5d002145246538a9b97bb9b'},
    'original_gpu_stage':{'path':'qa-output/dfine-windows-training-v2/00000000-0000-4000-8000-6a2e18cdebea.json','sha256':'29f692bd17b29dc47ba4a80449173686d2bc3f1c8a2289a1a79554beb5111b22'},
    'original_child_failure':{'path':'runtime/dfine-windows-training-v2/00000000-0000-4000-8000-6a2e18cdebea/failure.json','sha256':'e7b1d15d717a5fc782a40d699248fb95b138014ee20217bc8a0922732b234665'},
    'original_registration_sha256':'d826ad52dc155da583377f5a86089e25f61e52ca6de0bc2197961981551407dd',
    'original_elapsed_wall_seconds':0.6719999999913853,'original_attempt_state':'not_qualified',
    'original_native_cleanup_verified':True,'original_gpu_cleanup_verified':True,
    'source_gate_reproduced_code':'dfine_windows_migration_bounded_file_required',
    'failed_relative_source':'code/mnc_harness/__init__.py','failed_source_bytes':0,
    'failed_source_sha256':'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    'original_failure_rewritten':False,'owner_or_pid_checks_weakened':False,'resume_from_original_450':True}
MEMORY_PROFILE_RECOVERY={'purpose':'local_12gib_profile_trial_with_primary_failure_preservation_v1',
    'original_ledger':{'path':'qa-output/dfine-windows-training-v4-predecessor-run.json','sha256':'a5580346a9445702e666b65f38c361560681d668eccebf0a6bc0eee5362bbb06'},
    'original_attempt':{'path':'qa-output/dfine-windows-training-v3/00000000-0000-4000-8000-9399bef494b8-attempt.json','sha256':'cc7f7c9a877f2deb52d558de7dcc3cb4b0655e9e0f695de3bed56d1e9d410f27'},
    'original_gpu_stage':{'path':'qa-output/dfine-windows-training-v3/00000000-0000-4000-8000-f8eacf7683b0.json','sha256':'e0274a00977bfcbfc527ce924b634b3ee4044478ffaff34c2b3d603156848b96'},
    'original_child_failure':{'path':'runtime/dfine-windows-training-v2/00000000-0000-4000-8000-f8eacf7683b0/failure.json','sha256':'2503fec6b5509ad21bd155b0bfaf61cce81997f688bdb4a4137189ed8c1b36b5'},
    'original_progress':{'path':'runtime/dfine-windows-training-v2/00000000-0000-4000-8000-f8eacf7683b0/training/progress.jsonl','sha256':'70ca2be9476a177d3346b7adb9dda2187ea8f7a3387738bc1d6ff3c805f7c05f'},
    'original_contract':{'path':'mnc_harness/dfine_windows_training_contract_v3.py','sha256':'fad25644c5313e27a7c5cc82d04299f71296e6d7388f93c26afdf9571a34f341'},
    'original_registration_sha256':'d0230e638b5d55ce3bb79ad08fc2a999601a57f043c2c5c7e61899348406f7b8',
    'original_elapsed_wall_seconds':195.9539999999979,'original_attempt_state':'not_qualified',
    'original_native_cleanup_verified':True,'original_gpu_cleanup_verified':True,
    'first_forward_attempted':True,'completed_forward_or_backward_proven':False,'recorded_crop_events':0,
    'recorded_optimizer_commit_events':0,'original_failed_450_rng_restored':True,
    'previous_job_memory_max_bytes':8*1024**3,'successor_job_memory_max_bytes':12*1024**3,
    'previous_limit_reached_or_oom_cause_proven':False,'resource_profile_trial_not_guaranteed_fix':True,
    'original_failure_rewritten':False,'resume_from_original_450':True}
LIMITS={'gpu_uuid':GPU,'allocator_max_bytes':6*1024**3,'gpu_reserve_min_bytes':4*1024**3,
    'job_memory_max_bytes':12*1024**3,'host_reserve_min_bytes':4*1024**3,'disk_reserve_min_bytes':16*1024**3,
    'cpu_count':4,'priority_class':'BELOW_NORMAL','max_gpu_chunk_seconds':1800,'cpu_audit_timeout_seconds':900,
    'shutdown_reserve_seconds':180,'monitor_max_gap_seconds':5,'io_bytes_per_second':64*1024**2}


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(v):return digest(canonical(v))
def sha(v):return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def require(ok,code):
    if ok is not True:raise ValueError('dfine_windows_train_'+code)


def load(path,pin,name):
    # Reuse only the frozen bounded metadata reader; no model imports.
    p=PROJECT/MIGRATION['contract'][0];raw=p.read_bytes()
    require(digest(raw)==MIGRATION['contract'][1],'migration_contract_changed')
    reader=ModuleType('_windows_train_metadata_reader');reader.__file__=str(p);sys.modules[reader.__name__]=reader
    exec(compile(raw,str(p),'exec'),reader.__dict__)
    raw=reader.bounded_raw(path,pin,512*1024);m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);return m


def registration(v):
    require(type(v) is dict and set(v)=={'schema_version','purpose','review_ref','sources','migration_activation','migration_registration','migration_report','limits','bootstrap_recovery','memory_profile_recovery','checkpoint_recovery','local_pilot','backend_owner','normal_policy','pilot_predecessor','root_policy_review','startup_gap_recovery'}
        and type(v.get('schema_version')) is int and v['schema_version']==1 and v['purpose']=='reviewed_windows_same_run_normal_continuation_v8'
        and type(v.get('review_ref')) is str and v['review_ref'].startswith('repository:') and v['limits']==LIMITS
        and all(type(v['limits'][k]) is type(x) for k,x in LIMITS.items()),'trusted_registration_required')
    require(canonical(v.get('bootstrap_recovery'))==canonical(BOOTSTRAP_RECOVERY),'fixed_bootstrap_recovery_required')
    require(canonical(v.get('memory_profile_recovery'))==canonical(MEMORY_PROFILE_RECOVERY),'fixed_memory_profile_recovery_required')
    require(type(v['sources']) is dict and set(v['sources'])==set(SOURCES),'source_closure_required')
    for k,p in SOURCES.items():
        pin=v['sources'][k];require(type(pin) is dict and set(pin)=={'path','sha256'} and pin['path']==p and sha(pin['sha256']),'actual_sources_unregistered')
        if k in FIXED_CONTROL_SOURCES:require(pin['sha256']==FIXED_CONTROL_SOURCES[k],'fixed_control_source_changed')
        if k=='runtime':require(pin['sha256']==RUNTIME_SOURCE_SHA,'fixed_runtime_profile_changed')
        if k=='diagnostics':require(pin['sha256']==DIAGNOSTICS_SHA,'fixed_diagnostic_source_changed')
        if k=='resource_observation':require(sha(RESOURCE_OBSERVATION_SHA) and pin['sha256']==RESOURCE_OBSERVATION_SHA,
            'fixed_resource_observation_source_unregistered')
    require(canonical(v.get('startup_gap_recovery'))==canonical(STARTUP_GAP_RECOVERY),'fixed_startup_gap_recovery_required')
    validate_pilot_registration(v)
    recovery=v['checkpoint_recovery']
    require(type(recovery) is dict and set(recovery)=={'sources','report'} and type(recovery['sources']) is dict
        and set(recovery['sources'])==set(RECOVERY_SOURCES),'reviewed_checkpoint_recovery_required')
    for role,(path,pin) in RECOVERY_SOURCES.items():
        require(sha(pin) and recovery['sources'][role]=={'path':path,'sha256':pin},'fixed_recovery_sources_unregistered')
    pin=recovery['report']
    require(type(pin) is dict and set(pin)=={'path','sha256'} and sha(pin['sha256'])
        and Path(pin['path']).parent==Path('qa-output/dfine-windows-checkpoint-recovery-v1')
        and re.fullmatch('[0-9a-f-]{36}-recovery.json',Path(pin['path']).name) is not None,'actual_checkpoint_recovery_report_required')
    attempt=Path(pin['path']).name.removesuffix('-recovery.json')
    require(str(UUID(attempt))==attempt,'canonical_checkpoint_recovery_report_required')
    pin=v['migration_activation']
    require(type(pin) is dict and set(pin)=={'path','sha256'} and pin['path']==ACTIVATION and sha(pin['sha256']),
        'reviewed_migration_activation_required')
    for k in ('migration_registration','migration_report'):
        pin=v[k];require(type(pin) is dict and set(pin)=={'path','sha256'} and type(pin.get('path')) is str and sha(pin.get('sha256')),'actual_migration_unregistered')
        path=Path(pin['path']);require(not path.is_absolute() and '..' not in path.parts and '\\' not in pin['path']
            and ':' not in pin['path'] and path.parts[0] in ('configs','qa-output'),'fixed_evidence_path_required')
    return v


def pilot_modules(v):
    require(sha(LOCAL_PILOT_SHA) and sha(BACKEND_OWNER_SHA),'pilot_sources_pending')
    for role,pin in (('local_pilot',LOCAL_PILOT_SHA),('backend_owner',BACKEND_OWNER_SHA)):
        require(v['sources'][role]['sha256']==pin,'fixed_pilot_source_changed')
    return (load(PROJECT/SOURCES['local_pilot'],LOCAL_PILOT_SHA,'_fixed_local_train_pilot'),
        load(PROJECT/SOURCES['backend_owner'],BACKEND_OWNER_SHA,'_fixed_dfine_backend_owner'))


def validate_pilot_registration(v):
    pilot,backend=pilot_modules(v)
    require(canonical(v.get('local_pilot'))==canonical({'policy':pilot.POLICY,'reference':pilot.REFERENCE}),'fixed_pilot_policy_required')
    require(canonical(v.get('backend_owner'))==canonical({'path':backend.RELATIVE,'initial_source_report_sha256':
        '9f67445fa5e7225b0beec82fd427262fee7593f936c830e28a687b90ab6bc3cb',
        'initial_payload_sha256':'45d6b9a8ef6c08f55dbdfb0ce92b3a0b6ba5cc5c46783a829180f6cff463edfb',
        'initial_progress':RECOVERED,'initialization_or_backend_choice_by_this_profile':False}),'fixed_current_tip_record_required')
    require(canonical(v.get('normal_policy'))==canonical(NORMAL_POLICY),'normal_policy_not_reviewed')
    predecessor=v.get('pilot_predecessor') or {}
    require(type(predecessor) is dict and set(predecessor)=={'activation','report','ledger_snapshot'}
        and predecessor.get('activation')=={'path':PILOT_ACTIVATION[0],'sha256':PILOT_ACTIVATION[1]},'actual_pilot_predecessor_pending')
    for key,prefix in (('report','qa-output/dfine-windows-training-v6/'),('ledger_snapshot','qa-output/dfine-windows-training-v7/')):
        pin=predecessor.get(key)
        require(type(pin) is dict and set(pin)=={'path','sha256'} and sha(pin.get('sha256'))
            and type(pin.get('path')) is str and pin['path'].startswith(prefix) and '..' not in Path(pin['path']).parts
            and '\\' not in pin['path'] and Path(pin['path']).suffix=='.json','actual_pilot_predecessor_pending')
    review=v.get('root_policy_review')
    require(type(review) is dict and set(review)=={'path','sha256'} and sha(review.get('sha256'))
        and type(review.get('path')) is str and review['path'].startswith('qa-output/dfine-windows-training-v7/')
        and '..' not in Path(review['path']).parts and '\\' not in review['path'],'actual_policy_review_pending')


def pilot_predecessor(v):
    """Frozen V6 raw/stage proof over its immutable six-row snapshot only."""
    pin=v['pilot_predecessor'];activation=load(PROJECT/PILOT_ACTIVATION[0],PILOT_ACTIVATION[1],'_v7_actual_v6_activation')
    context=activation.prepare();parent=activation.core_parent();parent.unchanged(context)
    mc=context['mc'];old=context['historical_prefix'];expected=activation.activation_provenance(parent)
    raw=mc.bounded_raw(PROJECT/pin['report']['path'],pin['report']['sha256']);report=mc.parse(raw)
    snapshot=mc.parse(mc.bounded_raw(PROJECT/pin['ledger_snapshot']['path'],pin['ledger_snapshot']['sha256']))
    require(snapshot.get('anchor')==old['anchor'] and snapshot.get('capability_report')==old['capability_report']
        and type(snapshot.get('attempts')) is list and len(snapshot['attempts'])==6 and snapshot['attempts'][:5]==old['attempts']
        and snapshot.get('source_recoveries')==[*old['source_recoveries'],parent.checkpoint_recovery_link(context)]
        and snapshot.get('state')=='paused' and all(snapshot.get(k) is None for k in
            ('active_job_id','active_stage_job_id','active_stage_role')),'immutable_six_row_pilot_history_required')
    row=snapshot['attempts'][5];report_pin={'path':str(PROJECT/pin['report']['path']),'sha256':pin['report']['sha256']}
    initial=context['checkpoint_recovery']['proof']['durable_checkpoint']
    require(row.get('report')==report_pin and finite(row.get('elapsed_wall_seconds')) and row['elapsed_wall_seconds']>0
        and row.get('elapsed_wall_seconds')==report.get('elapsed_wall_seconds') and row.get('state')==report.get('state')
        and report.get('initial_resume')==initial and report.get('training_activation_provenance')==expected,'actual_pilot_cost_and_source_required')
    # Do not call activation.validate_success/parent.ledger: those inspect the
    # live V6 ledger and cannot replay history after V7 legitimately appends.
    proof=parent.c.classify(report,registration_value=context['registration'],initial_resume=initial,io=context['io'])
    require(proof==report.get('qualification') and proof['state']==report['state']
        and 650<proof['durable_checkpoint']['updates']<=700 and proof['training_completed'] is False,'actual_qualified_pilot_tip_required')
    for role in ('gpu','audit'):
        stage=report[role+'_stage'];stage_pin=report[role+'_report']
        observed=mc.parse(mc.bounded_raw(stage_pin['path'],stage_pin['sha256']))
        require(stage_pin['path']==str(parent.QA/(stage['job_id']+'.json'))
            and canonical(observed)==canonical({**stage,'training_activation_provenance':expected}),'actual_pilot_stage_raw_required')
    review=mc.parse(mc.bounded_raw(PROJECT/v['root_policy_review']['path'],v['root_policy_review']['sha256'],65536))
    require(review.get('purpose')=='root_reviewed_v6_pilot_for_normal_continuation_v7'
        and review.get('pilot_report')==pin['report'] and review.get('normal_policy')==NORMAL_POLICY
        and review.get('memory_floor_reduced') is False and review.get('whole_training_safety_qualified') is False,
        'actual_pilot_policy_review_required')
    return {'snapshot':snapshot,'snapshot_pin':pin['ledger_snapshot'],'report':report_pin,'proof':proof,
        'activation_provenance':expected,'root_policy_review':v['root_policy_review']}


def validate_normal_measurements(report,registration_value,initial_resume,durable):
    pilot,backend=pilot_modules(registration_value);gpu=report['gpu_stage'];leaf=gpu['result.json']['value']
    setup=gpu.get('suspended_setup') or {};baselines=gpu.get('baseline_snapshots') or {}
    times=[setup.get('heavy_source_revalidation_completed_monotonic'),baselines.get('first',{}).get('observed_monotonic'),
        baselines.get('second',{}).get('observed_monotonic'),setup.get('resume_requested_monotonic'),setup.get('resume_completed_monotonic')]
    require(setup.get('purpose')=='fresh_gpu_baseline_after_suspended_source_setup_v1'
        and setup.get('child_suspended_through_source_revalidation') is True
        and setup.get('native_controls_verified_before_gpu_baseline') is True
        and all(finite(t) for t in times) and times==sorted(times) and 0<=times[-1]-times[1]<=5
        and setup.get('telemetry_reset_after_resume') is False,'fresh_post_setup_pre_resume_gpu_baseline_required')
    require(650<initial_resume['updates']<durable['updates']<=2520
        and report.get('normal_policy_sha256')==fingerprint(NORMAL_POLICY),'normal_advancing_chunk_scope_required')
    row=report.get('backend_owner_reservation') or {};value=backend.validate(row.get('value'))
    require(row.get('sha256')==fingerprint(value) and row.get('original_two_locks_held') is True
        and value['selected_backend']=='windows_cuda' and value['active']=={
            'backend':'windows_cuda','attempt_id':report['attempt_id'],
            'parent_source_sha256':registration_value['sources']['parent']['sha256'],
            'registration_sha256':fingerprint(registration_value)}
        and value['latest']['source_report']==report.get('initial_qualified_report')
        and value['latest']['payload_sha256']==initial_resume['sha256']
        and {k:value['latest'][k] for k in RECOVERED}=={k:initial_resume[k] for k in RECOVERED},'retained_same_run_backend_reservation_required')
    observation=gpu.get('local_pilot_telemetry') or {}
    require(observation.get('purpose')==pilot.PURPOSE and type(observation.get('actual_snapshot_count')) is int
        and observation['actual_snapshot_count']>=3 and finite(observation.get('maximum_observed_gap_seconds'))
        and 0<=observation['maximum_observed_gap_seconds']<=5
        and type(observation.get('minimum_sampled_free_mib')) is int and observation['minimum_sampled_free_mib']>=4096
        and type(observation.get('device_total_mib')) is int
        and observation['device_total_mib']==gpu['baseline_snapshots']['first']['total_mib']
        and observation.get('maximum_sampled_whole_device_used_mib')==observation['device_total_mib']-observation['minimum_sampled_free_mib']
        and sha(observation.get('snapshot_sequence_sha256'))
        and finite(observation.get('first_observed_monotonic')) and finite(observation.get('last_observed_monotonic'))
        and observation['first_observed_monotonic']==gpu['baseline_snapshots']['first']['observed_monotonic']
        and observation['last_observed_monotonic']==gpu['post_gpu_snapshot']['observed_monotonic']
        and observation.get('per_process_memory_bytes','missing') is None and observation.get('per_process_memory_complete') is False
        and all(observation.get(k) is False for k in ('unsampled_peak_known','other_application_memory_attributed_to_ours',
            'new_pid_alone_caused_stop','display_stability_verified')),'sampled_aggregate_gpu_measurement_required')
    health=gpu.get('local_display_health') or {}
    require(type(health.get('baseline')) is dict and type(health.get('last')) is dict
        and health.get('display_stability_verified') is False,'honest_optional_display_measurement_required')
    pilot.check_display_health(health['baseline'],health['last'])
    measured=leaf.get('normal_measurement') or {}
    require(measured.get('purpose')==NORMAL_MEASUREMENT and measured.get('measurement_source_sha256')==LOCAL_PILOT_SHA
        and measured.get('normal_policy_sha256')==fingerprint(NORMAL_POLICY) and measured.get('fixed_target_stop_installed') is False
        and measured.get('original_peak_reset_calls')==1 and measured.get('original_peak_reset_completed') is True
        and measured.get('peak_reset_hook_installed') is True and measured.get('model_math_or_rng_changed') is False
        and measured.get('save_arguments_or_return_objects_transformed') is False,'original_reset_and_publisher_delegation_required')
    startup=measured.get('startup_peak_before_original_reset') or {};receipt=leaf.get('training_result') or {}
    for row,fields in ((startup,('allocated_bytes','reserved_bytes')),(receipt,('peak_allocated_bytes','peak_reserved_bytes'))):
        require(all(type(row.get(k)) is int for k in fields) and 0<=row[fields[0]]<=row[fields[1]]<=LIMITS['allocator_max_bytes'],
            'separate_startup_and_train_allocator_peaks_required')
    require(startup.get('scope')=='startup_through_resume_before_original_A5_reset' and startup.get('whole_device_peak') is False,
        'startup_peak_scope_required')
    require(leaf.get('stop_requested') in (None,'registered_chunk_deadline')
        and type(receipt.get('updates')) is int and durable['updates']<=receipt['updates']<=2520,
        'normal_deadline_or_completed_training_required')


def normal_measurement_state():
    return {'schema_version':1,'purpose':NORMAL_MEASUREMENT,'measurement_source_sha256':LOCAL_PILOT_SHA,
        'normal_policy_sha256':fingerprint(NORMAL_POLICY),'fixed_target_stop_installed':False,
        'original_peak_reset_calls':0,'original_peak_reset_completed':False,'peak_reset_hook_installed':False,
        'startup_peak_before_original_reset':None,'model_math_or_rng_changed':False,
        'save_arguments_or_return_objects_transformed':False}


def activated_migration(v):
    """The exact reviewed activation is an authority, not a patched old parent."""
    pin=v['migration_activation'];activation=load(PROJECT/pin['path'],pin['sha256'],'_windows_train_registered_migration_activation')
    require(v['migration_registration']['path']=='configs/dfine-windows-checkpoint-migration-v5.json'
        and activation.REGISTRATION==PROJECT/v['migration_registration']['path']
        and activation.REGISTRATION_SHA==v['migration_registration']['sha256']
        and activation.CONTRACT_SHA==MIGRATION['contract'][1] and activation.CORE_PARENT_SHA==MIGRATION['parent'][1],
        'actual_fixed_migration_activation_required')
    context=activation.prepare();migration=activation.core_parent()
    raw=migration.c.bounded_raw(PROJECT/v['migration_report']['path'],v['migration_report']['sha256'])
    report=migration.c.parse(raw);proof=activation.validate_success(report,context=context)
    return activation,migration,context,raw,report,proof


def prerequisites(v):
    """Only metadata/receipt replays, never reserves or starts migration/TRAIN."""
    registration(v)
    for pin in v['sources'].values():
        require(digest((PROJECT/pin['path']).read_bytes())==pin['sha256'],'registered_source_changed')
    activation,migration,context,raw,report,proof=activated_migration(v)
    cp=proof['durable_checkpoint'];require({k:cp[k] for k in INITIAL}==INITIAL and proof['training_run_id']==RUN
        and proof['training_resume_authorized'] is False and proof['rng_restored'] is False,'actual_migrated_450_required')
    fit_raw=context['fit_raw'];fit_report=migration.c.parse(fit_raw);fit=context['modules']['fit_contract'].validate_actual_fit_report(
        fit_report,expected_parent_sha256=context['registration']['sources']['fit_parent']['sha256'])
    require(fit['fit_probe_verified'] is True and fit['runtime_manifest_sha256']==RUNTIME_SHA and fit['binding']==cp['binding']
        and fit['probe_checkpoint_reuse_allowed'] is False,'actual_windows_fresh_fit_required')
    return {'migration':migration,'migration_activation':activation,'migration_context':context,'migration_report':report,'migration_raw':raw,'migration_proof':proof,
        'fit_report':fit_report,'fit_proof':fit,'initial_resume':cp,'binding':cp['binding'],
        'original_history':context['history'],'source_registration':v,'fit_raw':fit_raw}


def recovered_checkpoint(v):
    """A new CPU proof qualifies only its published generation, never the failure."""
    registration(v);record=v['checkpoint_recovery']
    for pin in record['sources'].values():
        require(digest((PROJECT/pin['path']).read_bytes())==pin['sha256'],'recovery_source_changed')
    pin=record['sources']['parent'];parent=load(PROJECT/pin['path'],pin['sha256'],'_fixed_windows_stopped_checkpoint_recovery')
    context=parent.prepare();raw_pin=record['report'];metadata=load(PROJECT/MIGRATION['contract'][0],MIGRATION['contract'][1],
        '_fixed_windows_stopped_recovery_metadata')
    raw=metadata.bounded_raw(PROJECT/raw_pin['path'],raw_pin['sha256'])
    proof=parent.validate_success(metadata.parse(raw),context=context)
    durable=proof.get('durable_checkpoint') or {}
    require(proof.get('state')=='windows_stopped_checkpoint_cpu_recovery_verified'
        and all(durable.get(k)==x for k,x in RECOVERED.items())
        and proof.get('payload_deserialized_weights_only_cpu') is True and proof.get('rng_schema_verified') is True
        and proof.get('rng_restored') is False and proof.get('training_attempt_qualified') is False
        and proof.get('original_failure_rewritten') is False,'actual_separate_cpu_checkpoint_recovery_required')
    for field,key in (('old_ledger_pin','original_ledger'),('original_failed_attempt','original_attempt'),('original_gpu_stage','original_gpu_stage')):
        expected=STOP_RECOVERY[key];observed=proof.get(field) or {}
        require(observed.get('sha256')==expected['sha256'] and Path(observed.get('path','')) in
            (Path(expected['path']),PROJECT/expected['path']),'fixed_stopped_lineage_required')
    return {'module':parent,'context':context,'proof':proof,'report':raw_pin,'raw':raw}


def native(report,*,gpu):
    require(type(report.get('pid')) is int and report['pid']>0 and type(report.get('process_created_filetime')) is int
        and report['process_created_filetime']>0 and type(report.get('owner_sid')) is str and report['owner_sid'].startswith('S-1-')
        and report.get('process_group')=='private_windows_job' and report.get('job_assigned_before_resume') is True
        and report.get('breakaway_allowed') is False and report.get('job_memory_max_bytes')==LIMITS['job_memory_max_bytes']
        and report.get('controls',{}).get('cpu_count')==4 and report['controls'].get('priority_class')=='BELOW_NORMAL',
        'native_owned_job_required')
    rows=report.get('observed_owned_members');require(type(rows) is list and 1<=len(rows)<=4096,'all_native_members_required')
    keys=set()
    for m in rows:
        require(type(m) is dict and set(m)=={'pid','process_created_filetime','owner_sid'} and type(m['pid']) is int and m['pid']>0
            and type(m['process_created_filetime']) is int and m['process_created_filetime']>0 and m['owner_sid']==report['owner_sid'],
            'native_member_unknown')
        k=m['pid'],m['process_created_filetime'];require(k not in keys,'duplicate_member');keys.add(k)
    require((report['pid'],report['process_created_filetime']) in keys and report.get('cleanup_verified') is True
        and type(report.get('remaining_processes')) is int and report['remaining_processes']==0,'actual_private_job_cleanup_required')
    if gpu:
        require(report.get('gpu_cleanup_verified') is True and report.get('post_gpu_all_owned_members_absent') is True,'actual_gpu_cleanup_required')
    require(finite(report.get('elapsed_wall_seconds')) and report['elapsed_wall_seconds']>0,'actual_cost_required')


def snapshot(value):
    require(type(value) is dict and value.get('gpu_uuid')==GPU and value.get('process_inventory_complete') is True
        and value.get('device_memory_complete') is True and value.get('per_process_memory_complete') is False
        and value.get('per_process_memory_bytes','missing') is None and value.get('process_type_known') is False
        and all(type(value.get(k)) is int for k in ('total_mib','free_mib')) and 0<=value['free_mib']<=value['total_mib']
        and type(value.get('process_ids')) is list and all(type(v) is int and v>0 for v in value['process_ids'])
        and value['process_ids']==sorted(set(value['process_ids'])) and finite(value.get('observed_monotonic')),
        'complete_typed_gpu_inventory_required')
    return value


def checkpoint_memory_lifecycle(value,*,gpu,initial_resume,durable):
    """Own measured cache boundaries under the explicitly registered local cap."""
    require(type(value) is list and 3<=len(value)<=200 and value[0].get('operation')=='restore',
        'checkpoint_memory_lifecycle_required')
    saved=[]
    fields=('process_private_commit_bytes','process_peak_commit_bytes','process_working_set_bytes',
        'job_peak_process_commit_bytes','job_peak_total_commit_bytes','job_memory_limit_bytes',
        'cuda_allocated_bytes','cuda_reserved_bytes')
    for index,entry in enumerate(value):
        operation=entry.get('operation')
        require(type(entry) is dict and operation==('restore' if index==0 else 'save')
            and entry.get('original_called') is True and entry.get('original_completed') is True,
            'original_checkpoint_io_completion_required')
        rows=entry.get('snapshots')
        require(type(rows) is list and len(rows)==3 and [row.get('stage') for row in rows]==[
            'before_cache_release','after_cache_release','after_original_'+operation],
            'checkpoint_memory_stages_required')
        for row in rows:
            memory=row.get('memory') or {}
            require(all(type(memory.get(key)) is int and memory[key]>=0 for key in fields)
                and memory['job_memory_limit_bytes']==LIMITS['job_memory_max_bytes']
                and memory['process_private_commit_bytes']<=LIMITS['job_memory_max_bytes']
                and memory['job_peak_total_commit_bytes']<=LIMITS['job_memory_max_bytes']
                and memory['cuda_allocated_bytes']<=memory['cuda_reserved_bytes']<=LIMITS['allocator_max_bytes']
                and all(type(memory.get(key)) is type(gpu[key]) and memory[key]==gpu[key]
                    for key in ('pid','owner_sid','process_created_filetime')),
                'actual_owned_checkpoint_memory_required')
        if operation=='save':
            require(type(entry.get('updates')) is int and type(entry.get('cursor')) is dict,
                'checkpoint_memory_cursor_required')
            saved.append(entry)
    require(saved[0]['updates']==initial_resume['updates'] and saved[0]['cursor']==initial_resume['cursor']
        and saved[-1]['updates']==durable['updates'] and saved[-1]['cursor']==durable['cursor']
        and all(a['updates']<b['updates'] for a,b in zip(saved,saved[1:])),
        'checkpoint_memory_progress_required')


def validate_stage_parent_guard(report,leaf,registration):
    history=report['observed_owned_members']
    guard=load(PROJECT/SOURCES['parent_guard'],FIXED_CONTROL_SOURCES['parent_guard'],'_train_parent_guard_replay')
    proof=report.get('parent_guard') or {};worker=leaf.get('parent_guard') or {}
    header=proof.get('header');guard.validate_header(header)
    require(header['job_id']==report['job_id'] and header['cwd']==report['cwd']
        and header['parent_source_sha256']==registration['sources']['parent']['sha256'] and header['registration_sha256']==fingerprint(registration)
        and header['child']=={k:report[k] for k in ('pid','owner_sid','process_created_filetime')}
        and proof.get('readonly_native_sampling') is True and proof.get('child_io_duration_is_resource_gap') is False
        and type(proof.get('checks')) is int and proof['checks']>=1
        and guard.finite(proof.get('observed_max_gap_seconds')) and 0<=proof['observed_max_gap_seconds']<=guard.GAP
        and proof.get('final_freshness_checked') is True and guard.finite(proof.get('final_check_monotonic')),
        'actual_parent_native_guard_required')
    guard.validate_heartbeat(proof['first'],header,now=proof['first']['sampled_monotonic'])
    guard.validate_heartbeat(proof['last'],header,now=proof['final_check_monotonic'],previous_sequence=proof['checks'])
    require(proof['first']['sequence']==1 and proof['last']['sequence']==proof['checks']
        and type(proof.get('observed_owned_members')) is list and all(row in history for row in proof['observed_owned_members'])
        and worker.get('header')==header and type(worker.get('observed_sequence')) is int
        and 1<=worker['observed_sequence']<=proof['checks'] and worker.get('inter_io_elapsed_is_resource_gap') is False
        and worker.get('last_heartbeat',{}).get('sequence')==worker['observed_sequence']
        and type(worker.get('direct_native_checks')) is int and worker['direct_native_checks']>=1
        and guard.finite(worker.get('maximum_direct_check_duration_seconds')) and 0<=worker['maximum_direct_check_duration_seconds']<=guard.GAP,
        'child_parent_guard_freshness_required')
    guard.validate_heartbeat(worker['last_heartbeat'],header,now=worker['last_heartbeat']['sampled_monotonic'],previous_sequence=worker['observed_sequence'])
    require(proof['first']['sampled_monotonic']<=worker['last_heartbeat']['sampled_monotonic']<=proof['last']['sampled_monotonic']
        <=proof['final_check_monotonic'] and (proof['checks']!=1 or proof['first']==proof['last']),
        'actual_parent_guard_time_order_required')

def validate_publication(value):
    require(type(value) is dict and value.get('publisher_sha256')==FIXED_CONTROL_SOURCES['control_publisher']
        and type(value.get('budget_seconds')) is float and value['budget_seconds']==.5
        and type(value.get('completed_calls')) is int and value['completed_calls']>=1
        and type(value.get('failed_calls')) is int and value['failed_calls']==0
        and type(value.get('total_retries')) is int and value['total_retries']>=0
        and type(value.get('maximum_publication_seconds')) in (int,float) and 0<=value['maximum_publication_seconds']<=.5
        and type(value.get('retry_winerrors')) is dict and set(value['retry_winerrors'])<={'5'}
        and all(type(n) is int and n>=0 for n in value['retry_winerrors'].values())
        and sum(value['retry_winerrors'].values())==value['total_retries']
        and value.get('sample_values_regenerated') is False and value.get('immutable_payload_or_source_modified') is False,
        'bounded_control_publication_required')
    rows=value.get('last_by_kind');require(type(rows) is dict and set(rows)=={'heartbeat','report'},'control_publication_kinds_required')
    for kind,row in rows.items():
        require(type(row) is dict and row.get('kind')==kind and row.get('budget_seconds')==.5
            and type(row.get('elapsed_seconds')) in (int,float) and 0<=row['elapsed_seconds']<=value['maximum_publication_seconds']
            and type(row.get('retries')) is int and 0<=row['retries']<=64 and type(row.get('attempts')) is int
            and row['attempts']==row['retries']+1 and row.get('retry_winerrors')==[5]*row['retries']
            and row.get('atomic_publish_succeeded') is True and row.get('same_prepared_temporary') is True
            and row.get('sample_values_regenerated') is False and row.get('immutable_payload_or_source_modified') is False,
            'completed_control_publish_call_required')

def validate_stage_publication(report,registration):
    validate_publication(report.get('control_publication'))
    require(report.get('publication_snapshot_excludes_current_report_call') is True,'publication_snapshot_scope_required')
    metadata=load(PROJECT/MIGRATION['contract'][0],MIGRATION['contract'][1],'_train_publication_metadata_reader')
    path=PROJECT/'runtime/dfine-windows-training-v2'/report['job_id']/'control-publication-receipt.json'
    value=metadata.parse(metadata.bounded_raw(path,limit=65536))
    require(type(value.get('schema_version')) is int and value['schema_version']==1
        and value.get('purpose')=='completed_windows_control_report_publication_v1'
        and value.get('job_id')==report['job_id'] and value.get('report_sha256')==fingerprint(report)
        and value.get('parent_source_sha256')==registration['sources']['parent']['sha256']
        and value.get('registration_sha256')==fingerprint(registration)
        and value.get('cleanup_verified') is True and type(value.get('remaining_processes')) is int
        and value['remaining_processes']==0,'final_control_publication_receipt_required')
    validate_publication(value.get('control_publication'))
    final=value['control_publication'];before=report['control_publication']
    require(final['completed_calls']==before['completed_calls']+1
        and final['last_by_kind']['heartbeat']==before['last_by_kind']['heartbeat']
        and final['total_retries']>=before['total_retries'],'final_control_publication_counter_required')
    return fingerprint(value)


def classify(report,*,registration_value,initial_resume,io):
    registration(registration_value);native(report['gpu_stage'],gpu=True);native(report['audit_stage'],gpu=False)
    require(report.get('startup_gap_recovery')==startup_recovery_link(registration_value),'retained_exact_startup_failure_required')
    admission=report.get('prelaunch_resource_admission') or {}
    require(admission.get('purpose')=='read_only_local_train_normal_admission_v1'
        and admission.get('admitted') is True and admission.get('policy_changed') is True and admission.get('policy_sha256')==fingerprint(NORMAL_POLICY)
        and all(admission.get(k) is False for k in ('model_execution_attempted','gpu_context_created','training_attempt_reserved'))
        and admission.get('reason') is None and finite(admission.get('elapsed_wall_seconds')) and admission['elapsed_wall_seconds']>=0
        and type(admission.get('snapshots')) is list and len(admission['snapshots'])==2,
        'fresh_prelaunch_admission_required')
    first,second=(snapshot(v) for v in admission['snapshots'])
    require(first['total_mib']==second['total_mib']
        and min(first['free_mib'],second['free_mib'])>=9512
        and type(admission.get('host',{}).get('available_ram_bytes')) is int
        and admission['host']['available_ram_bytes']>=LIMITS['job_memory_max_bytes']+LIMITS['host_reserve_min_bytes']
        and type(admission['host'].get('disk_free_bytes')) is int
        and admission['host']['disk_free_bytes']>=LIMITS['disk_reserve_min_bytes'],'provisional_measured_admission_and_unchanged_host_required')
    recovery=report.get('checkpoint_recovery') or {}
    require(report.get('normal_continuation_predecessor')==registration_value['pilot_predecessor'],
        'retained_actual_pilot_predecessor_required')
    require(report.get('mode')=='continue_training' and recovery.get('purpose')=='separately_audited_windows_stopped_checkpoint_continuation_v1'
        and recovery.get('actual_recovery_report')==registration_value['checkpoint_recovery']['report']
        and recovery.get('recovery_sources')==registration_value['checkpoint_recovery']['sources']
        and recovery.get('predecessor')==STOP_RECOVERY and recovery.get('original_training_attempt_qualified') is False,
        'separate_stopped_checkpoint_recovery_link_required')
    require(canonical(report.get('bootstrap_recovery'))==canonical(BOOTSTRAP_RECOVERY),'retained_bootstrap_failure_required')
    require(canonical(report.get('memory_profile_recovery'))==canonical(MEMORY_PROFILE_RECOVERY),'retained_memory_trial_failure_required')
    require(report.get('source_pins_unchanged') is True and report.get('original_ledger_unchanged') is True
        and report.get('source_registration_sha256')==fingerprint(registration_value)
        and report.get('training_run_id')==RUN and report.get('confidence','missing') is None,'same_run_profile_required')
    gpu=report['gpu_stage'];audit=report['audit_stage']
    require(type(gpu.get('result.json')) is dict and type(audit.get('result.json')) is dict,
        'actual_gpu_and_cpu_results_required')
    leaf=gpu['result.json'].get('value',{});after=audit['result.json'].get('value',{})
    for stage,role,used in ((gpu,'train_gpu',True),(audit,'post_exit_cpu_audit',False)):
        usage=stage.get('parent_kernel_job_memory') or {}
        require(usage.get('purpose')=='parent_kernel_owned_job_peak_memory_v1' and usage.get('job_id')==stage['job_id']
            and usage.get('protection_verified') is True and usage.get('native_limits_verified') is True
            and usage.get('host_check_status')=='verified' and usage.get('host_error_type') is None and usage.get('host_error_code') is None
            and usage.get('job_memory_limit_bytes')==LIMITS['job_memory_max_bytes']
            and all(type(usage.get(k)) is int and 0<=usage[k]<=LIMITS['job_memory_max_bytes']
                for k in ('peak_process_commit_bytes','peak_job_commit_bytes'))
            and usage['peak_process_commit_bytes']<=usage['peak_job_commit_bytes']
            and type(usage.get('host_available_ram_bytes')) is int and usage['host_available_ram_bytes']>=LIMITS['host_reserve_min_bytes']
            and finite(usage.get('observed_monotonic')) and finite(usage.get('sample_duration_seconds'))
            and 0<=usage['sample_duration_seconds']<=5 and usage.get('queried_parent_owned_job_handle') is True
            and usage.get('child_reported_estimate') is False,'parent_kernel_job_peak_and_host_required')
        require(stage.get('source_registration_sha256')==fingerprint(registration_value) and stage.get('role')==role
            and stage.get('cwd')==str(PROJECT/'runtime/dfine-windows-training-v2'/stage['job_id'])
            and stage.get('gpu_used') is used and stage.get('gpu_queried') is used
            and stage.get('resource_observation_failure') is None
            and not any(k.endswith('_error_type') for k in stage) and stage.get('error_type') is None,
            'actual_stage_source_and_no_control_error_required')
        artifact=stage.get('result.json') or {};body=artifact.get('value')
        require(type(body) is dict and digest(canonical(body))==artifact.get('sha256')
            and Path(artifact.get('path',''))==PROJECT/'runtime/dfine-windows-training-v2'/stage['job_id']/'result.json',
            'actual_worker_result_raw_pin_required')
        before=body.get('native_before') or {};after_native=body.get('native_after') or {}
        require(before==after_native and before.get('pid')==stage['pid'] and before.get('owner_sid')==stage['owner_sid']
            and before.get('process_created_filetime')==stage['process_created_filetime'] and before.get('job_memory_max_bytes')==LIMITS['job_memory_max_bytes']
            and before.get('cpu_affinity_mask')==stage['controls'].get('cpu_affinity_mask') and before.get('cpu_count')==4
            and before.get('priority_class')=='BELOW_NORMAL' and before.get('gpu_uuid','missing')==(GPU if used else None),
            'worker_native_prepost_required')
        validate_stage_parent_guard(stage,body,registration_value)
        require(stage['parent_guard']['last']['sampled_monotonic']<=usage['observed_monotonic']
            and 0<=usage['observed_monotonic']-stage['parent_guard']['last']['sampled_monotonic']<=5,
            'parent_kernel_peak_observation_time_required')
        validate_stage_publication(stage,registration_value)
        monitor=stage.get('resource_monitor') or {}
        require(type(monitor.get('checks')) is int and monitor['checks']>0 and finite(monitor.get('max_gap_seconds'))
            and 0<=monitor['max_gap_seconds']<=5
            and monitor['checks']==stage['parent_guard']['checks']
            and monitor['max_gap_seconds']==stage['parent_guard']['observed_max_gap_seconds'],'continuous_parent_monitor_required')
    require(leaf.get('state')=='windows_a5_training_exited' and leaf.get('original_a5_sha256')==A5_SHA
        and leaf.get('train_code_unchanged') is True and leaf.get('model_math_unchanged') is True and leaf.get('resume_from_coco') is False
        and gpu.get('failure.json') is None and leaf.get('binding')==initial_resume['binding'],'actual_resumed_a5_required')
    diagnostics=leaf.get('training_failure_boundaries') or {}
    require(type(diagnostics.get('schema_version')) is int and diagnostics['schema_version']==1
        and diagnostics.get('purpose')=='original_forward_and_assets_failure_boundaries_v1'
        and all(type(diagnostics.get(k)) is int for k in ('forward_entries','forward_completions','forward_failures',
            'assets_entries','assets_completions','assets_failures','diagnostic_error_count'))
        and leaf.get('diagnostic_original_bindings_verified') is True
        and type(diagnostics.get('forward_entries')) is int and diagnostics['forward_entries']>0
        and diagnostics.get('forward_completions')==diagnostics['forward_entries']
        and type(diagnostics.get('assets_entries')) is int and diagnostics['assets_entries']>0
        and diagnostics.get('assets_completions')==diagnostics['assets_entries']
        and diagnostics.get('forward_failures')==0 and diagnostics.get('assets_failures')==0
        and diagnostics.get('primary_forward_exception') is None and diagnostics.get('source_audit_exception') is None
        and diagnostics.get('diagnostic_error_count')==0 and diagnostics.get('diagnostic_errors')==[]
        and diagnostics.get('original_forward_code_unchanged') is True and diagnostics.get('original_assets_code_unchanged') is True
        and diagnostics.get('arguments_or_return_objects_transformed') is False and diagnostics.get('model_math_or_rng_changed') is False
        and diagnostics.get('raw_messages_locals_tensors_or_exception_objects_saved') is False,
        'original_compute_and_audit_diagnostics_complete_required')
    rows=diagnostics.get('first_forward_snapshots')
    require(type(rows) is list and len(rows)==2 and [row.get('stage') for row in rows]==[
        'before_original_forward','after_original_forward']
        and all(row.get('memory',{}).get('state')=='measured_fields_present' for row in rows),
        'first_forward_actual_memory_required')
    for row in rows:
        memory=row['memory'];fields=('process_private_commit_bytes','process_peak_commit_bytes','process_working_set_bytes',
            'job_peak_process_commit_bytes','job_peak_total_commit_bytes','job_memory_limit_bytes','cuda_allocated_bytes','cuda_reserved_bytes')
        require(all(type(memory.get(k)) is int and memory[k]>=0 for k in fields)
            and memory['job_memory_limit_bytes']==LIMITS['job_memory_max_bytes']
            and memory['process_private_commit_bytes']<=LIMITS['job_memory_max_bytes']
            and memory['job_peak_total_commit_bytes']<=LIMITS['job_memory_max_bytes']
            and memory['cuda_allocated_bytes']<=memory['cuda_reserved_bytes']<=LIMITS['allocator_max_bytes']
            and all(memory.get(k)==gpu[k] for k in ('pid','owner_sid','process_created_filetime')),
            'first_forward_owned_memory_values_required')
    rng=leaf.get('restore_evidence',{})
    require(all(rng.get(k) is True for k in ('python_rng_equal','torch_rng_equal','cuda_rng_equal','original_restore_called'))
        and rng.get('rng_reset_after_restore') is False and rng.get('backend_training_bitwise_identity_claimed') is False
        and all(rng.get(k)==initial_resume[k] for k in INITIAL),'actual_restored_rng_required')
    require(after.get('state')=='post_gpu_exit_runtime_inputs_checkpoint_verified' and after.get('gpu_used') is False
        and after.get('gpu_queried') is False and after.get('runtime')==leaf.get('runtime_before')
        and after.get('inputs')==leaf.get('inputs_before') and after.get('gpu_stage_job_id')==gpu['job_id']
        and audit.get('failure.json') is None and type(audit.get('exit_code')) is int and audit['exit_code']==0,
        'post_exit_cpu_runtime_and_inputs_required')
    runtime=after.get('runtime') or {}
    require(runtime.get('manifest_sha256')==RUNTIME_SHA and runtime.get('actual_all_file_sha256_verified') is True
        and runtime.get('pth_executed') is False,'actual_full_runtime_inventory_required')
    for name in ('environment','base_python'):
        entry=runtime.get(name) or {};require(type(entry.get('file_count')) is int and entry['file_count']>0
            and type(entry.get('bytes')) is int and entry['bytes']>0 and sha(entry.get('inventory_sha256')),'actual_runtime_tree_required')
    inputs=after.get('inputs') or {};binding=initial_resume['binding']
    require(inputs.get('source_tree_fingerprint')==binding.get('source_tree_fingerprint')
        and inputs.get('weights_sha256')==binding.get('coco_initial_sha256')
        and inputs.get('train_member_fingerprint')==binding.get('train_member_fingerprint')
        and inputs.get('settings_sha256')==binding.get('settings_sha256') and type(inputs.get('image_count')) is int
        and inputs['image_count']==542,'original_full_train_input_proof_required')
    baseline=gpu.get('baseline_snapshots') or {};first=snapshot(baseline.get('first'));second=snapshot(baseline.get('second'));post=snapshot(gpu.get('post_gpu_snapshot'))
    require(first.get('gpu_uuid')==GPU and second.get('gpu_uuid')==GPU and post.get('gpu_uuid')==GPU
        and first.get('total_mib')==second.get('total_mib')
        and type(first.get('free_mib')) is int and type(second.get('free_mib')) is int
        and min(first['free_mib'],second['free_mib'])>=9512
        and all(row['pid'] not in post.get('process_ids',[]) for row in gpu['observed_owned_members']),
        'actual_pilot_admission_and_cleanup_required')
    durable=after['durable_checkpoint'];io.counts(durable)
    require(durable['binding']==initial_resume['binding'] and durable['updates']>initial_resume['updates']
        and after.get('publication_source_sha256')==registration_value['sources']['io']['sha256']
        and after.get('selected_payload_bytes_reverified') is True and leaf.get('durable_checkpoint')==durable,'advancing_published_checkpoint_required')
    checkpoint_memory_lifecycle(leaf.get('checkpoint_lifecycle'),gpu=gpu,initial_resume=initial_resume,durable=durable)
    receipt=leaf.get('training_result') or {}
    validate_normal_measurements(report,registration_value,initial_resume,durable)
    if durable['cursor']=={'epoch':40,'index':0} and durable['updates']==2520 and durable['committed_exposures']==39920:
        require(receipt.get('training_completed') is True and gpu['exit_code']==0,'actual_full_training_completion_required')
        return {'state':'windows_same_run_training_completed','durable_checkpoint':durable,'training_completed':True,'performance_qualified':False,'confidence':None}
    require(gpu['exit_code']==75 and leaf.get('stop_requested')=='registered_chunk_deadline','normal_deadline_required')
    return {'state':'windows_training_chunk_paused','durable_checkpoint':durable,'training_completed':False,'performance_qualified':False,'confidence':None}
