"""Stage100 v8: atomic worker controls and exact two-stop continuation.

The failed v6/v7 receipts keep517.579s cost and46/0 observed forwards. Worker
controls use the existing atomic guardian helper. The prior2.6s/7s trial stays;
no actual failed stat was retained, so the observed error cause is not proven.
"""
from __future__ import annotations
import ast,hashlib,json,math,sys
from copy import deepcopy
from pathlib import Path
from types import ModuleType

BASE=('tools/lab-dinov3-7b-train-v3.py','fd4c540a0294e67816da56012a8fa82c9ab316f5d41e025fb3b779babeac81c9')
RUN='00000000-0000-4000-8000-aef4a21cff09';FIRST='00000000-0000-4000-8000-4ca406afcbfc'
REG_SHA='7174bde64b8bfd7d12ab73e1171aa62ac84d96b5196f6eba7296265ffd91f865'
BASELINE_SHA='a8456acb5c71efdf6dbf0cbc2c9eed2740fd35a46810d4ca03afff6126b20a95'
SUPPLEMENT_SHA='41f053e5abd0031f1deca0b70132d5969923c6ed52ee11524e00019f127be299'
LINEAGE={'worker_sha256':'83f14870a790d6da2a52bfd8c753c1ef8fb61eead5ebeadda0f364f8f40c3bde',
 'guard_sha256':'722cec56108de0bbdd84777847e3a5a63bcba523f5fc419fa15e0e32472473f1'}
CEILING=100;STAGE_SECONDS=7200;GUARD_SECONDS=1800;COMPUTE_SECONDS=1050
REPLAY_JOB='00000000-0000-4000-8000-a049997880b8'
V6_PREFIX_SHA='77018ebc7ec39c97fa847ee40deba6e0e7dc78f40e0b9617c4c636df0c64cb7b'
REPLAY_PREFIX_SHA='169fe515719e53f0e5654a048aa2e591eabf3f20b8e8029835e27f5077cd9b18'
REPLAY_RAW_SHA='4e33751bfc4e40967d1c471854f2e73c48589eecb1eb5ff0a77c0975c0ca489f'
REPLAY_OUTER_SHA='7a5c2a411ab753a7af3086451c6f25dace02fbaa9ba05b223bd5d1cdef0cd591'
REPLAY_POST_SHA='cf6aa5d07f8df56ca613b469b999365e306cbaf2e785d5ee8d8f06a9343c7783'
REPLAY_CLAIM_SHA='ec84c3e1972fb6e9a06559c7084715df7483ee049b1f6d910d0ccef047e351ea'
REPLAY={'purpose':'explicit_committed_first1_replay_after_exact_clean_v6_stop_v7','failed_job_id':REPLAY_JOB,
 'failed_raw_sha256':REPLAY_RAW_SHA,'failed_qualification_sha256':REPLAY_OUTER_SHA,'poststop_metadata_sha256':REPLAY_POST_SHA,
 'failed_elapsed_wall_seconds':296.10999999998603,'failed_outcome_preserved':True,'original_failed_receipt_reclassified':False,
 'observed_forward_started':46,'observed_forward_completed':46,'completed_unsaved_optimizer_updates':5,'remaining_unsaved_micro_forwards':6,
 'last_in_memory_optimizer_steps':6,'last_in_memory_cursor':{'epoch':0,'index':48},'committed_optimizer_steps':1,
 'committed_tile_forwards':8,'committed_payload_sha256':'8c26c157dde6548b7df87d664723528f112905577639db5ba46406fd66bf7cc6',
 'journal_sha256':'dd9629f544e46b74e6a48b69d9bf2aa5c05716e9e3145ccc6e1f5a5ebeaeea6b',
 'reexposure_from_committed_checkpoint_explicit':True,'discarded_in_memory_work_is_not_committed_progress':True}
ATOMIC_STOP_JOB='00000000-0000-4000-8000-649be2560f1e'
ATOMIC_STOP_RAW_SHA='f19ee1e1deaf8a22b9f5a370820264cf6a90353f87b49fb335d4eab04df1a984'
ATOMIC_STOP_OUTER_SHA='672065ed65e12e28dc23de147a5c95945fd85fe53b02ba56be09f53e29315497'
ATOMIC_STOP_POST_SHA='409dc676f28c51fe6a88cdeee864a892d392683831fa3ec82fd49363fcf64e2a'
ATOMIC_STOP_CLAIM_SHA='16eae893509c8bfceb336a359ac91d062f5030ff651351d6a0c60b00b69050a4'
REPLAY.update(purpose='explicit_committed_first1_replay_after_exact_two_clean_stops_v8',
 total_failed_stage_wall_seconds=517.5789999999979,additional_failed_attempt={
 'job_id':ATOMIC_STOP_JOB,'raw_sha256':ATOMIC_STOP_RAW_SHA,'qualification_sha256':ATOMIC_STOP_OUTER_SHA,
 'poststop_metadata_sha256':ATOMIC_STOP_POST_SHA,'elapsed_wall_seconds':221.46900000001187,
 'observed_forward_started':0,'observed_forward_completed':0,'completed_unsaved_optimizer_updates':0,
 'journal_sha256':'d2683734dbb6d5e32b9b177b6281480fb4d49443c5414390fce8f81a642d3748'})
ATOMIC={'purpose':'existing_guard_atomic_worker_control_publication_v8','worker_controls_use_existing_guard_helper':True,
 'additional_worker_allowed_name':'quiescence-compute-finished.json','guardian_allowed_names_unchanged':True,
 'partial_file_visibility_source_bug_fixed':True,'exact_prior_failed_stat_cause_proven':False}
TIMING={'purpose':'explicit_no_launch_settle_trial_v7','frozen_protocol_SHA_reused':True,'prior_CPU_timing_proof_claimed_for_new_constants':False,
 'post_drain_settle_seconds':2.6,'worker_release_wait_seconds':7.,'quiet_observation_seconds':2.1,'utilization_threshold_changed':False,
 'other_resource_watchdogs_changed':False,'NVML_self_lag_cause_proven':False}
_NAMESPACE=None

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('DINO_7B_stage100_'+code)

def configure_quiet_timing(protocol):
    require(protocol.PURPOSE=='selected_gpu_cuda_drained_quiet_window_v2' and protocol.QUIET_SECONDS==2.1
        and protocol.SAMPLE_GAP_SECONDS==.5 and protocol.BURST_SECONDS==4. and protocol.BOUNDARY_GRACE_SECONDS==3.
        and (protocol.SETTLE_SECONDS,protocol.RELEASE_WAIT_SECONDS) in ((1.1,5.),(2.6,7.)),'exact_protocol_timing_basis_required')
    protocol.SETTLE_SECONDS=2.6;protocol.RELEASE_WAIT_SECONDS=7.
    return protocol


def validate_replay_evidence(raw,outer,post):
    require(sha(canonical(raw))==REPLAY_RAW_SHA and sha(canonical(outer))==REPLAY_OUTER_SHA
        and sha(json.dumps(post,sort_keys=True,separators=(',',':')).encode())==REPLAY_POST_SHA,'exact_retained_failed_and_poststop_bytes_required')
    require(raw['job_id']==outer['job_id']==REPLAY_JOB and raw['cleanup_verified'] is True and raw['ssh_connection_closed'] is True
        and outer['state']=='not_qualified' and outer['cleanup_verified'] is True and outer['ssh_connection_closed'] is True
        and outer['elapsed_wall_seconds']==REPLAY['failed_elapsed_wall_seconds'] and len(raw['audits'])==2,'exact_failed_clean_receipts_required')
    for audit in raw['audits']:
        r=audit['receipt'];require(audit['unit_inactive'] is True and audit['guardian_identity_absent'] is True
            and audit['proc_scan_complete'] is True and audit['source_pins_unchanged'] is True
            and audit['owned_cwd_processes']==audit['cgroup_members']==[] and r['worker_cleanup_verified'] is True
            and r['remaining_worker_processes']==r['remaining_owned_gpu_processes']==0 and r['job_id']==REPLAY_JOB
            and sha(canonical(r['training_claim']))==REPLAY_CLAIM_SHA,'both_retained_typed_cleanup_results_required')
    o=post['observation'];p=o['pointer'];j=o['journal']
    require(post['SSH_closed'] is True and post['original_report_sha256']==REPLAY_RAW_SHA and post['local_active_owner']=={
        'active':False,'cleanup_verified':True,'job_id':REPLAY_JOB} and o['job_id']==REPLAY_JOB and o['run_id']==RUN
        and o['source_pins_unchanged'] is True and o['owned_processes']==[] and o['unit']['MainPID']=='0'
        and o['unit']['ActiveState']=='inactive' and o['unit']['LoadState']=='not-found'
        and o['recorded_original_owner']['matching_original_GPU_processes']==[]
        and all(v['same_process_present'] is False for v in o['recorded_original_owner']['known_process_observations'])
        and p['updates']==1 and p['committed_exposures']==8 and p['cursor']=={'epoch':0,'index':8}
        and p['payload_sha256']==REPLAY['committed_payload_sha256'] and p['pointer_sha256']=='ab56180d6c7ecc4cd594b110781c9ad4711536af54fb9d0cfa9552a81b928676'
        and j['sha256']==REPLAY['journal_sha256'] and j['event_counts']=={'chunk_started':1,'forward_started':46,'forward_completed':46,'completed_accumulation':5}
        and j['last_completed_accumulation']['optimizer_steps']==6 and j['last_completed_accumulation']['cursor']=={'epoch':0,'index':48},
        'committed_first1_and_explicit_unsaved_reexposure_required')
    return deepcopy(REPLAY)


def validate_atomic_stop_evidence(raw,outer,post):
    require(sha(canonical(raw))==ATOMIC_STOP_RAW_SHA and sha(canonical(outer))==ATOMIC_STOP_OUTER_SHA
        and sha(json.dumps(post,sort_keys=True,separators=(',',':')).encode())==ATOMIC_STOP_POST_SHA,'exact_atomic_stop_evidence_required')
    require(raw['job_id']==outer['job_id']==ATOMIC_STOP_JOB and raw['cleanup_verified'] is True and raw['ssh_connection_closed'] is True
        and outer['state']=='not_qualified' and outer['cleanup_verified'] is True and outer['ssh_connection_closed'] is True
        and outer['elapsed_wall_seconds']==REPLAY['additional_failed_attempt']['elapsed_wall_seconds'] and len(raw['audits'])==2,
        'exact_failed_v7_clean_receipts_required')
    for audit in raw['audits']:
        r=audit['receipt'];require(audit['unit_inactive'] is True and audit['guardian_identity_absent'] is True
            and audit['proc_scan_complete'] is True and audit['source_pins_unchanged'] is True
            and audit['owned_cwd_processes']==audit['cgroup_members']==[] and r['worker_cleanup_verified'] is True
            and r['remaining_worker_processes']==r['remaining_owned_gpu_processes']==0 and r['job_id']==ATOMIC_STOP_JOB
            and sha(canonical(r['training_claim']))==ATOMIC_STOP_CLAIM_SHA,'both_v7_typed_cleanup_results_required')
    o=post['observation'];p=o['pointer'];j=o['journal']
    require(post['SSH_closed'] is True and post['original_report_sha256']==ATOMIC_STOP_RAW_SHA
        and post['local_active_owner']=={'active':False,'cleanup_verified':True,'job_id':ATOMIC_STOP_JOB}
        and o['job_id']==ATOMIC_STOP_JOB and o['run_id']==RUN and o['source_pins_unchanged'] is True
        and o['owned_processes']==[] and o['unit']['MainPID']=='0' and o['unit']['ActiveState']=='inactive' and o['unit']['LoadState']=='not-found'
        and o['recorded_original_owner']['matching_original_GPU_processes']==[]
        and all(v['same_process_present'] is False for v in o['recorded_original_owner']['known_process_observations'])
        and p['updates']==1 and p['committed_exposures']==8 and p['cursor']=={'epoch':0,'index':8}
        and p['payload_sha256']==REPLAY['committed_payload_sha256'] and p['pointer_sha256']=='ab56180d6c7ecc4cd594b110781c9ad4711536af54fb9d0cfa9552a81b928676'
        and j['sha256']==REPLAY['additional_failed_attempt']['journal_sha256'] and j['event_counts']=={
            'chunk_started':1,'forward_started':0,'forward_completed':0,'completed_accumulation':0} and j['last_completed_accumulation'] is None,
        'v7_remote_committed_first1_and_zero_new_exposure_required')
    return deepcopy(REPLAY)


def stage_limits(ledger,registration,baseline,*,prefix,reserved=False):
    require(sha(canonical(registration))==REG_SHA and sha(canonical(baseline))==BASELINE_SHA,'actual_first1_baseline_required')
    require(ledger['run_id']==RUN and ledger['attempts'][:3]==baseline['attempts'] and ledger['chunks_reserved']==len(ledger['attempts']),
        'failed_history_and_first1_preserved')
    require(sha(canonical(prefix))==REPLAY_PREFIX_SHA and prefix['attempts'][:3]==baseline['attempts']
        and ledger['attempts'][:5]==prefix['attempts'],'only_exact_two_failed_clean_prefix_allowed')
    value=deepcopy(ledger);active=None
    if reserved:
        require(len(value['attempts'])>=6,'continuation_after_actual_first1_only');active=value['attempts'].pop()
        require(value['active']=={'attempt_id':active['attempt_id'],'phase':'final','owner_sha256':active['owner_sha256']}
            and active['status']=='reserved' and active['phase']=='final' and active['operation']=='fit','same_reserved_continuation_required')
    else:require(value['active'] is None,'active_or_unknown_attempt_held')
    steps=1;spent=prefix['elapsed_wall_seconds']-baseline['elapsed_wall_seconds']
    require(math.isclose(spent,REPLAY['total_failed_stage_wall_seconds'],abs_tol=1e-8),'original_failed_stage_cost_preserved')
    for row in value['attempts'][5:]:
        require(row['status']=='finished' and row['outcome']=='paused' and row['cleanup_verified'] is True
            and row['phase']=='final' and row['operation']=='fit' and row['predecessor_progress']['optimizer_steps']==steps
            and row['max_updates']==CEILING-steps and row['requested_wall_seconds']==GUARD_SECONDS,'only_clean_paused_stage_chunks_required')
        next_steps=row['progress']['optimizer_steps'];require(type(next_steps) is int and steps<next_steps<=CEILING,'bounded_new_progress_required')
        seconds=row['elapsed_wall_seconds'];require(type(seconds) in (int,float) and math.isfinite(seconds) and seconds>=0,'finite_stage_cost_required')
        steps=next_steps;spent+=seconds
    require(value['tips']['final']['progress']['optimizer_steps']==steps and all(value['tips'][p] is None for p in ('fold0','fold1','fold2'))
        and math.isclose(value['elapsed_wall_seconds']-baseline['elapsed_wall_seconds'],spent,abs_tol=1e-8),'latest_same_phase_tip_and_cost_required')
    remaining=CEILING-steps;require(0<=remaining<=99 and spent<=STAGE_SECONDS,'stage_ceiling_or_wall_exhausted')
    if reserved:
        require(remaining>0 and active['max_updates']==remaining and active['requested_wall_seconds']==GUARD_SECONDS
            and active['predecessor_progress']==value['tips']['final']['progress'] and active['predecessor_sha256']==value['tips']['final']['checkpoint_sha256']
            and spent+GUARD_SECONDS<=STAGE_SECONDS,'remaining_updates_and_newstage_two_hour_budget_required')
    return {'optimizer_steps':steps,'remaining_updates':remaining,'elapsed_stage_seconds':spent,
        'can_reserve':remaining>0 and spent+GUARD_SECONDS<=STAGE_SECONDS}

def execution_binding(spec):
    require(spec.command.entrypoint_sha256==sha(Path(__file__).read_bytes()),'actual_execution_worker_required')
    return {'actual_execution':{'worker_sha256':spec.command.entrypoint_sha256,'guard_sha256':spec.guardian_sha256},
        'checkpoint_lineage':deepcopy(LINEAGE),'checkpoint_source_bytes_rewritten':False,'run_id':RUN,'phase':'final',
        'quiet_timing_adapter':deepcopy(TIMING),'explicit_uncommitted_replay':deepcopy(REPLAY),'atomic_worker_controls':deepcopy(ATOMIC)}

def bridge_state(state,spec):
    token=execution_binding(spec);prior=getattr(state,'_stage100_explicit_lineage',None)
    if prior is not None:require(prior==token,'state_execution_pair_changed');return
    original=state.make_binding
    def make_binding(registration,phase_plan,*,worker_sha256,guard_sha256,state_source_sha256,contract_source_sha256):
        pair={'worker_sha256':worker_sha256,'guard_sha256':guard_sha256}
        require(registration['run_id']==RUN and phase_plan['phase']=='final'
            and pair in (token['actual_execution'],LINEAGE),'explicit_execution_or_saved_lineage_required')
        return original(registration,phase_plan,worker_sha256=LINEAGE['worker_sha256'],guard_sha256=LINEAGE['guard_sha256'],
            state_source_sha256=state_source_sha256,contract_source_sha256=contract_source_sha256)
    state.make_binding=make_binding;state._stage100_explicit_lineage=token

def namespace():
    global _NAMESPACE
    if _NAMESPACE is not None:return _NAMESPACE
    here=Path(__file__).absolute();path=here.with_name('stage100-worker-basis.py')
    if not path.exists():path=here.parents[1]/BASE[0]
    raw=path.read_bytes();require(sha(raw)==BASE[1],'frozen_worker_basis_changed')
    m=ModuleType('_fixed_7B_stage100_worker');m.__file__=str(path);sys.modules[m.__name__]=m;exec(compile(raw,str(path),'exec'),m.__dict__)
    m.MAX_COMPUTE_SECONDS=COMPUTE_SECONDS;m.execution_binding=execution_binding;_NAMESPACE=m
    tree=ast.parse(raw);approval=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='validate_approval')
    count=0
    for n in ast.walk(approval):
        if isinstance(n,ast.Constant) and type(n.value) is int and n.value==3600:n.value=GUARD_SECONDS;count+=1
    require(count==2,'exact_two_worker_wall_limits_required')
    run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_entrypoint');count=0
    for n in ast.walk(run):
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='immutable' and len(n.args)==2 and isinstance(n.args[1],ast.Dict):
            if any(isinstance(k,ast.Constant) and k.value=='saved_reloaded_all_state_equal' for k in n.args[1].keys):
                n.args[1].keys.append(ast.Constant(value='execution_source_binding'));n.args[1].values.append(ast.parse('execution_binding(spec)',mode='eval').body);count+=1
    require(count==1,'exact_one_result_lineage_field_required')
    writer=next(n for n in run.body if isinstance(n,ast.FunctionDef) and n.name=='write_once');count=0
    for n in ast.walk(writer):
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='immutable' and [ast.unparse(v) for v in n.args]==['cwd / name','value']:
            n.func=ast.Attribute(value=ast.Name(id='guard',ctx=ast.Load()),attr='_quiescence_write_once',ctx=ast.Load())
            n.args=[ast.Name(id=v,ctx=ast.Load()) for v in ('spec','name','value')];n.keywords=[ast.keyword(arg='producer',value=ast.Constant(value='worker'))];count+=1
    require(count==1,'exact_one_atomic_worker_control_site_required')
    exec(compile(ast.fix_missing_locations(ast.Module(body=[approval,run],type_ignores=[])),str(here),'exec'),m.__dict__)
    original_packages=m.packages;original_approval=m.validate_approval
    def packages(spec):
        values=original_packages(spec);bridge_state(values['dinov3_7b_train_state_v1'],spec);return values
    def validate_approval(spec,*,guard,monitor=None):
        value=original_approval(spec,guard=guard,monitor=monitor);cwd=Path(spec.cwd);pins=dict(spec.command.readonly_file_pins)
        require(pins.get(str(cwd/'stage100-baseline-ledger.json'))==BASELINE_SHA
            and pins.get(str(cwd/'externally-verified-exit-supplement.json'))==SUPPLEMENT_SHA,'actual_history_source_pins_required')
        baseline=json.loads(m.read(cwd/'stage100-baseline-ledger.json',128*1024,BASELINE_SHA))
        m.read(cwd/'externally-verified-exit-supplement.json',32768,SUPPLEMENT_SHA)
        require(pins.get(str(cwd/'stage100-recovery-prefix-v8.json'))==REPLAY_PREFIX_SHA
            and pins.get(str(cwd/'stage100-replay-authority-v8.json'))==sha(canonical(REPLAY)),'exact_replay_authority_pins_required')
        prefix=json.loads(m.read(cwd/'stage100-recovery-prefix-v8.json',128*1024,REPLAY_PREFIX_SHA))
        require(json.loads(m.read(cwd/'stage100-replay-authority-v8.json',16384,sha(canonical(REPLAY))))==REPLAY,'explicit_replay_authority_required')
        stage_limits(value['ledger'],value['registration'],baseline,prefix=prefix,reserved=True)
        if len(value['ledger']['attempts'])==6:
            require(value['previous_claim']=={'path':'/tmp/mnc-harness-1015/dinov3-7b-train-v1/'+RUN+'/claims/'+ATOMIC_STOP_JOB+'.json',
                'sha256':ATOMIC_STOP_CLAIM_SHA,'terminal_report_sha256':ATOMIC_STOP_RAW_SHA},'exact_failed_v7_prior_claim_required')
        require(value['phase']=='final' and value['source_binding']['worker_source_sha256']==LINEAGE['worker_sha256']
            and value['source_binding']['guard_source_sha256']==LINEAGE['guard_sha256'],'original_checkpoint_lineage_required')
        return value
    m.packages=packages;m.validate_approval=validate_approval;return m

def __getattr__(name):
    if name.startswith('__'):raise AttributeError(name)
    return getattr(namespace(),name)
