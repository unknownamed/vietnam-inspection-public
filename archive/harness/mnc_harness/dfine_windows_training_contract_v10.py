"""One measured same-run 950->1000 trial; no ML/native work on import.

V8's native, RNG, publication, full-input, and cleanup checks remain in force.
Only the retained950 lineage, private directory,16GiB Job/24GiB admission and
existing publish-then-stop target change. This is not a performance result.
"""
from __future__ import annotations
import ast
from copy import deepcopy
from pathlib import Path
from textwrap import dedent
from mnc_harness import dfine_windows_training_contract_v9 as previous

PROJECT=Path(__file__).resolve().parents[1]
BASE=previous.BASE
_base=previous.verified_module(*BASE,'_fixed_v10_native_validators')
for _name in ('RUN','IDENTITY','A5_SHA','GEOMETRY_SHA','MIGRATION','RUNTIME_SHA','GPU','PROTOCOL',
    'NORMAL_POLICY','NORMAL_MEASUREMENT','LIMITS','FIXED_CONTROL_SOURCES','DIAGNOSTICS_SHA',
    'RESOURCE_OBSERVATION_SHA','BACKEND_OWNER_SHA','INITIAL','RECOVERED'):
    globals()[_name]=deepcopy(getattr(_base,_name))
for _name in ('canonical','digest','fingerprint','sha','finite','require','load'):
    globals()[_name]=getattr(_base,_name)
STAGE_ROOT='runtime/dfine-windows-training-v10'
PURPOSE='reviewed_same_run_stopped950_to1000_memory_trial_v10'
PROFILE='profiles/dfine-windows-training-v10/mnc_harness/'
RUNTIME_SOURCE=PROFILE+'dfine_windows_runtime.py'
RUNTIME_SOURCE_SHA='1955ffa06c1f727d8a4494b88d29fe9c0efb9d394de7a1472ff5346bab4a0ba5'
LOCAL_PILOT_SHA='2018dbc23775e391bd92cb9861fac0d749000ac06329a37546b03b687e05e6e5'
IO_SHA=previous.IO_SHA
SOURCE_PROGRESS={'updates':950,'committed_exposures':15050,'cursor':{'epoch':15,'index':80}}
ORIGIN={'path':'qa-output/dfine-windows-v9-stopped-checkpoint-audit-v1/9e3d0233-controller-change-v2-qualified.json',
    'sha256':'42fd9566cb3377d1dae004abd3521b93552e9309aec6274091e9b40b8ce84bcd'}
ORIGIN_PAYLOAD='e4c56ec4bc8163bd8b8c7e61985d366009917751c09cb3e86bc24cbbb8ad2ad3'
QUALIFIER={'path':'tools/qualify-dfine-stopped950-controller-change-v2.py',
    'sha256':'ac95c48df1dbb04b742ad043de5e10c3898230b1d1424450d4ecd6533f3e71d7'}
PUBLICATION={'path':'qa-output/dfine-windows-v9-stopped-checkpoint-audit-v1/9e3d0233-root-published950.json',
    'sha256':'203bc708b53ac7b25bff1b09e390b65ddd59b385a71bce08bbb9e1b182310c87'}
ORIGINAL_PROGRESS={'path':'runtime/dfine-windows-lab-return-training-v1/00000000-0000-4000-8000-92490ceb2959/training/progress.jsonl',
    'sha256':'c11fcebdb1ed28b4baf5033067db11337b7226faa518a741c930ef8e6863ec85'}
STOP_REASON='pilot_published_target_1000'
NORMAL_POLICY.update(purpose=PURPOSE,job_memory_max_bytes=16*1024**3,host_admission_min_bytes=24*1024**3,
    initial_minimum_updates_exclusive=949,trial_initial_updates=950,trial_target_updates=1000,
    host_commit_admission_min_bytes=24*1024**3,host_commit_live_min_bytes=4*1024**3)
LIMITS['job_memory_max_bytes']=16*1024**3
FIXED_CONTROL_SOURCES['parent_guard']='53c3efb8204493c749061cd10a9ecfeacc09ece19e4cfb67183cee1f8297620e'
SOURCES=deepcopy(_base.SOURCES)
SOURCES.update(contract='mnc_harness/dfine_windows_training_contract_v10.py',
    worker='mnc_harness/adapters/dfine_windows_training_worker_v10.py',parent='tools/run-dfine-windows-training-v10.py',
    runtime=RUNTIME_SOURCE,parent_guard=PROFILE+'dfine_windows_parent_guard.py',local_pilot=PROFILE+'dfine_windows_local_pilot.py')


def registration(value):
    require(type(value) is dict and set(value)=={'schema_version','purpose','sources','predecessor_qualifier',
        'predecessor_report','publication_report','normal_policy'} and type(value.get('schema_version')) is int
        and value['schema_version']==1 and value.get('purpose')==PURPOSE and value.get('normal_policy')==NORMAL_POLICY
        and value.get('predecessor_qualifier')==QUALIFIER and value.get('predecessor_report')==ORIGIN
        and value.get('publication_report')==PUBLICATION,'actual950_trial_registration_required')
    require(type(value['sources']) is dict and set(value['sources'])==set(SOURCES),'exact_source_closure_required')
    fixed={**FIXED_CONTROL_SOURCES,'io':IO_SHA,'runtime':RUNTIME_SOURCE_SHA,'diagnostics':DIAGNOSTICS_SHA,
        'resource_observation':RESOURCE_OBSERVATION_SHA,'local_pilot':LOCAL_PILOT_SHA,'backend_owner':BACKEND_OWNER_SHA}
    for role,path in SOURCES.items():
        previous.evidence_pin(value['sources'][role],path=path)
        if role in fixed:require(value['sources'][role]['sha256']==fixed[role],'fixed_native_or_math_source_changed')
    return value


def pilot_modules(value):
    return (load(PROJECT/SOURCES['local_pilot'],LOCAL_PILOT_SHA,'_v10_trial_pilot'),
        load(PROJECT/SOURCES['backend_owner'],BACKEND_OWNER_SHA,'_v10_original_owner'))


def stable_qualification(value):
    require(type(value) is dict,'qualified950_object_required')
    return {k:v for k,v in value.items() if k!='metadata_replay_elapsed_seconds'}


def validate_predecessor(retained,replayed,publication):
    require(stable_qualification(retained)==stable_qualification(replayed)
        and retained.get('state')=='stopped950_CPU_artifact_recovered_with_retained_native_controller_identity'
        and retained.get('cleanup_verified') is True and retained.get('original_failures_rewritten') is False
        and retained.get('controller_source_changed_during_execution') is True
        and retained.get('original_source_pins_unchanged_claimed') is False,
        'actual_retained950_metadata_replay_required')
    initial=retained['durable_checkpoint']
    require(all(initial.get(k)==v for k,v in SOURCE_PROGRESS.items()) and initial.get('sha256')==ORIGIN_PAYLOAD
        and initial.get('bytes')==751602840 and initial.get('gradients_pending') is False,
        'latest_full950_state_not_800_rollback_required')
    require(publication.get('state')=='exact_CPU_owner_cleared_and_qualified950_tip_published'
        and publication.get('qualified_updates')==950 and publication.get('committed_exposures')==15050
        and publication.get('cursor')==SOURCE_PROGRESS['cursor'] and publication.get('payload_sha256')==ORIGIN_PAYLOAD
        and publication.get('active','missing') is None and publication.get('revision')==29
        and publication.get('qualification',{}).get('sha256')==ORIGIN['sha256']
        and Path(publication['qualification']['path']).resolve()==(PROJECT/ORIGIN['path']).resolve(),
        'actual_root950_publication_required')
    return initial


def validate_lineage(report,value,initial):
    require(report.get('same_run_stopped950_recovery')==ORIGIN and report.get('original_history_preserved') is True
        and report.get('mode')=='continue_training' and report.get('global_initial_checkpoint')==initial,
        'same950_full_native_state_and_history_required')
    require(950<=initial['updates']<2520,'same950_foundation_and_successor_scope_required')
    admission=report.get('prelaunch_resource_admission') or {};host=admission.get('host') or {}
    require(all(type(host.get(k)) is int and host[k]>=24*1024**3
        for k in ('available_ram_bytes','available_commit_bytes')),'fresh24GiB_RAM_and_commit_admission_required')


def retained_tail(raw):
    import json
    rows=[json.loads(line) for line in raw.splitlines()]
    last=max(i for i,row in enumerate(rows) if row.get('event')=='optimizer_committed')
    require(all(rows[last].get(k)==v for k,v in SOURCE_PROGRESS.items())
        and [row.get('event') for row in rows[last+1:]]==['crop_exposed'],
        'retained950_uncommitted_tail_not_erased_required')
    return {'source_progress':ORIGINAL_PROGRESS,'completed_crops':1,'failed_forward_attempts':1,
        'failed_crop_exposure_count_known':False,'repeated_committed_updates':0}


def validate_trial_stop(leaf,durable,initial):
    measured=leaf.get('normal_measurement') or {}
    if initial['updates']>=1000:
        require(measured.get('fixed_target_stop_installed') is False
            and leaf.get('stop_requested') in (None,'registered_chunk_deadline'),
            'normal_continuation_without_trial_stop_required')
        return
    require(durable['updates']<=1000,'trial_cannot_advance_beyond1000')
    require(measured.get('fixed_target_stop_installed') is True and measured.get('target_updates')==1000,
        'fixed1000_original_publisher_stop_required')
    if durable['updates']==1000:
        target=measured.get('target_publication') or {}
        require(measured.get('target_save_completed') is True and measured.get('owned_stop_handler_called') is True
            and leaf.get('stop_requested')==STOP_REASON
            and all(target.get(k)==durable[k] for k in ('path','sha256','bytes'))
            and target.get('receipt_sha256')==durable['receipt']['sha256']
            and target.get('pointer_sha256')==durable['pointer']['sha256'],
            'actual1000_publication_before_owned_stop_required')
    else:
        require(measured.get('target_save_completed') is False and measured.get('owned_stop_handler_called') is False
            and leaf.get('stop_requested')=='registered_chunk_deadline','partial_trial_only_original_deadline_required')


def build_validators():
    """Recompile fixed validators with the new resource globals; no old12GiB closures."""
    tree=ast.parse(_base.__verified_source_raw__);nodes={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    names=('native','snapshot','checkpoint_memory_lifecycle','validate_stage_parent_guard','validate_publication',
        'validate_stage_publication','validate_normal_measurements','classify')
    bodies=[deepcopy(nodes[name]) for name in names];classifier=bodies[-1]
    removed={'retained_exact_startup_failure_required','retained_actual_pilot_predecessor_required',
        'separate_stopped_checkpoint_recovery_link_required','retained_bootstrap_failure_required','retained_memory_trial_failure_required'}
    kept=[];seen=set()
    for node in classifier.body:
        code=None
        if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id=='require':
            tail=node.value.args[-1]
            if isinstance(tail,ast.Constant):code=tail.value
        if code in removed:seen.add(code);continue
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='recovery' for t in node.targets):continue
        kept.append(node)
    require(seen==removed,'fixed_V8_history_shape_changed')
    classifier.body=kept
    classifier.body.insert(1,ast.parse('validate_lineage(report, registration_value, initial_resume)').body[0])
    require(isinstance(classifier.body[-3],ast.If),'fixed_V8_completion_shape_changed')
    classifier.body[-3:]=ast.parse(dedent("""
        validate_trial_stop(leaf, durable, initial_resume)
        if durable['cursor']=={'epoch':40,'index':0} and durable['updates']==2520 and durable['committed_exposures']==39920:
            require(receipt.get('training_completed') is True and gpu['exit_code']==0,'actual_full_training_completion_required')
            return {'state':'windows_same_run_training_completed','durable_checkpoint':durable,'training_completed':True,'trial_completed':False,'performance_qualified':False,'confidence':None}
        require(gpu['exit_code']==75 and receipt.get('training_completed') is False, 'owned_trial_or_deadline_stop_exit_required')
        return {'state':'windows_memory_trial_1000_completed' if initial_resume['updates']<1000 and durable['updates']==1000 else 'windows_training_chunk_paused',
            'durable_checkpoint':durable,'training_completed':False,'trial_completed':initial_resume['updates']<1000 and durable['updates']==1000,
            'performance_qualified':False,'confidence':None}
    """)).body
    counts={'path':0,'scope':0,'target_flag':0,'stop':0}
    class Trial(ast.NodeTransformer):
        def visit_Constant(self,node):
            if node.value=='runtime/dfine-windows-training-v2':counts['path']+=1;return ast.copy_location(ast.Constant(STAGE_ROOT),node)
            return node
        def visit_Compare(self,node):
            text=ast.unparse(node)
            if text=="650 < initial_resume['updates'] < durable['updates'] <= 2520":
                counts['scope']+=1;return ast.copy_location(ast.parse("950 <= initial_resume['updates'] < durable['updates'] <= 2520",mode='eval').body,node)
            if text=="measured.get('fixed_target_stop_installed') is False":
                counts['target_flag']+=1;return ast.copy_location(ast.parse("measured.get('fixed_target_stop_installed') is (initial_resume['updates'] < 1000)",mode='eval').body,node)
            if text=="leaf.get('stop_requested') in (None, 'registered_chunk_deadline')":
                counts['stop']+=1;return ast.copy_location(ast.parse("leaf.get('stop_requested') in (None, STOP_REASON, 'registered_chunk_deadline')",mode='eval').body,node)
            return self.generic_visit(node)
    assembled=Trial().visit(ast.Module(body=bodies,type_ignores=[]));ast.fix_missing_locations(assembled)
    require(counts=={'path':3,'scope':1,'target_flag':1,'stop':1},'fixed_V8_trial_derivation_shape_changed')
    namespace=dict(_base.__dict__);namespace.update(globals());exec(compile(assembled,str(Path(__file__)),'exec'),namespace)
    return namespace


_validators=build_validators()
for _name in ('native','snapshot','checkpoint_memory_lifecycle','validate_stage_parent_guard','validate_publication',
    'validate_stage_publication','validate_normal_measurements','classify'):
    globals()[_name]=_validators[_name]


def normal_measurement_state():
    return {'schema_version':1,'purpose':NORMAL_MEASUREMENT,'measurement_source_sha256':LOCAL_PILOT_SHA,
        'normal_policy_sha256':fingerprint(NORMAL_POLICY),'fixed_target_stop_installed':False,
        'original_peak_reset_calls':0,'original_peak_reset_completed':False,'peak_reset_hook_installed':False,
        'startup_peak_before_original_reset':None,'model_math_or_rng_changed':False,
        'save_arguments_or_return_objects_transformed':False}
