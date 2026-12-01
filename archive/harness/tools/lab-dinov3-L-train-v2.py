"""Fixed original-TRAIN L chunk frontend for a new protected shared profile.

Import is metadata only. No DEV, weights download, model-family change, or
capability-head reuse. The guardian alone owns admission, lifetime and cleanup.
"""
from __future__ import annotations
from copy import deepcopy
from dataclasses import asdict
import hashlib,importlib,json,os,re,stat,sys,time
from pathlib import Path
from types import ModuleType
from uuid import UUID

ROOT=Path('/tmp/mnc-harness-1015');UID=1015
SCOPE='dinov3_L_original_TRAIN_frozen_BF16_FP32_head_shared_chunk_v1'
CANDIDATE='dinov3-l-lvd-same-boxhead-control-v1'
CAPABILITY_PROOF_SHA='7bd28a501331d8cf6857b1cc5fcb92eb686eb6a12ff1fc78464d660638b428af'
RESUME_PROOF_SHA='3b747f1d4f7859d60caddd3e60d0e651520a608e62d1f7350e6997d1ca65fbf0'
SOURCE_PINS={
    'package-init.py':('__init__.py','77372cdb1edaaf7e62ef46d5878ae7679b3c2362545fb6309cb6abc71c9ce520'),
    'fixed-head.py':('dinov3_detection_candidate.py','8d7a48e061d75e82e7f438d5bc8f6e259b545cc1e97ed1a132e8e31365d5cf62'),
    'typed-state.py':('dfine_checkpoint_migration.py','dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de'),
    'train-contract.py':('dinov3_L_train_contract_v2.py','936aae84b40673ea36a4df38948bb47d6faee10bdf32e2ff2729a1f25559234f'),
    'train-state.py':('dinov3_L_train_state_v1.py','31bf94474a9df5d092389ee0ff70e4192ae49f0e04a249ce414337657927020b'),
    'train-geometry.py':('dfine_training.py','410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'),
    'checkpoint-transport.py':('adapters/dfine_worker_v5.py','a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e')}
MANIFEST_SHA='5447c0f48f01ac66397cb06fb89107bfeb71ab364e56f2051e15522dac79990c'
GROUPS_SHA='bc4ba0e84bb5f22cd186e0a73ca22a476acf651bde81ced785dd39f245ed4da6'
LOADER_SHA='265aaab2dc1dacb3f1071d8f6e0546265ee5dda7b17516264ceda77ef2065c31'
ASSET_ROOT=ROOT/'assets/dfine-train-seed42-v2'
MAX_COMPUTE_SECONDS=1050

def require(ok,code):
    if ok is not True:raise ValueError('lab_DINO_L_train_'+code)
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def key(s):return s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns
def private(path,*,directory=False):
    p=Path(path);s=p.lstat()
    require(not p.is_symlink() and not getattr(s,'st_file_attributes',0)&0x400
        and (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode)) and s.st_uid==UID
        and stat.S_IMODE(s.st_mode)==(0o700 if directory else 0o600) and (directory or s.st_nlink==1),'private_owned_path_required')
    return s
def read(path,limit,pin=None):
    p=Path(path);before=private(p);require(0<before.st_size<=limit,'bounded_metadata_required')
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        require(key(os.fstat(f.fileno()))==key(before),'opened_metadata_changed');raw=f.read(limit+1)
        require(key(os.fstat(f.fileno()))==key(before)==key(private(p)),'metadata_changed')
    require(len(raw)==before.st_size and (pin is None or sha(raw)==pin),'source_or_metadata_pin_changed');return raw
def immutable(path,value):
    p=Path(path);raw=canonical(value)
    with os.fdopen(os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    private(p);return sha(raw)
def module(path,pin,name):
    p=Path(path);raw=read(p,512*1024,pin);m=ModuleType(name);m.__file__=str(p);sys.modules[name]=m
    exec(compile(raw,str(p),'exec'),m.__dict__);return m

def packages(spec):
    """Make a standard package only from exact guardian-pinned source bytes."""
    cwd=Path(spec.cwd);private(cwd,directory=True);pins=dict(spec.command.readonly_file_pins)
    package_root=cwd/'fixed-source';package=package_root/'mnc_harness'
    for folder in (package_root,package,package/'adapters'):
        if not folder.exists():folder.mkdir(mode=0o700)
        private(folder,directory=True)
    for source,(relative,pin) in SOURCE_PINS.items():
        require(pins.get(str(cwd/source))==pin,'package_source_not_registered')
        raw=read(cwd/source,512*1024,pin);target=package/relative
        if target.exists():require(read(target,512*1024,pin)==raw,'staged_package_changed')
        else:
            with os.fdopen(os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if str(package_root) not in sys.path:sys.path.insert(0,str(package_root))
    loaded={name:importlib.import_module('mnc_harness.'+name) for name in
        ('dinov3_detection_candidate','dinov3_L_train_contract_v2','dinov3_L_train_state_v1','dfine_checkpoint_migration')}
    for name,m in loaded.items():require(Path(m.__file__)==package/(name+'.py'),'exact_standard_package_context_required')
    return loaded

def validate_approval(spec,*,guard,monitor=None):
    require(spec.policy.mode=='shared_training' and spec.command.training_scope==SCOPE
        and spec.policy.max_runtime_seconds==1800 and spec.policy.lease_ttl_seconds==5
        and spec.policy.cpu_cores==4 and spec.policy.memory_max_bytes==8*1024**3
        and spec.policy.host_memory_reserve_bytes==32*1024**3 and spec.policy.gpu_budget_mib==12000
        and spec.policy.gpu_free_reserve_mib==16384 and spec.policy.gpu_context_reserve_mib==1024
        and spec.command.entrypoint==spec.cwd+'/lab-dinov3-L-train-v1.py','exact_protected_TRAIN_scope_required')
    cwd=Path(spec.cwd);pin=spec.command.training_approval_pin
    require(pin[0]==str(cwd/'training-approval.json'),'approval_path_changed')
    value=json.loads(read(pin[0],2*1024**2,pin[1]));p=packages(spec);contract=p['dinov3_L_train_contract_v2'];state=p['dinov3_L_train_state_v1']
    fields={'schema_version','purpose','job_id','training_run_id','chunk_index','phase','registration','ledger','ledger_sha256',
        'request_sha256','predecessor','previous_claim','capability_proof_sha256','compute_wall_seconds','source_binding'}
    require(type(value) is dict and set(value)==fields and value['schema_version']==1 and type(value['schema_version']) is int
        and value['purpose']==SCOPE and value['job_id']==spec.job_id and value['capability_proof_sha256']==CAPABILITY_PROOF_SHA
        and value['compute_wall_seconds']==MAX_COMPUTE_SECONDS,'exact_TRAIN_approval_fields_required')
    require(str(UUID(value['training_run_id']))==value['training_run_id'] and value['phase'] in contract.PHASES,'independent_run_phase_required')
    registration=contract.validate_registration(value['registration']);ledger=contract.validate_ledger(value['ledger'],registration)
    active=ledger['attempts'][-1];require(ledger['active'] is not None and ledger['ledger_sha256']==value['ledger_sha256']
        and registration['run_id']==value['training_run_id'] and ledger['chunks_reserved']==value['chunk_index']+1
        and active['attempt_id']==spec.job_id and active['phase']==value['phase'] and active['status']=='reserved','latest_reserved_attempt_required')
    request=json.loads(read(cwd/'train-request.json',128*1024,value['request_sha256']))
    require(dict(spec.command.readonly_file_pins).get(str(cwd/'train-request.json'))==value['request_sha256']
        and request['job_id']==spec.job_id and request['run_id']==registration['run_id'] and request['phase']==value['phase']
        and request['predecessor']==value['predecessor'] and request['source_binding']==value['source_binding'],'request_and_approval_binding_changed')
    plan=registration['phases'][value['phase']]
    binding=state.make_binding(registration,plan,worker_sha256=spec.command.entrypoint_sha256,guard_sha256=spec.guardian_sha256,
        state_source_sha256=SOURCE_PINS['train-state.py'][1],contract_source_sha256=SOURCE_PINS['train-contract.py'][1])
    require(binding==value['source_binding'] and request['max_updates']==active['max_updates'] and request['operation']==active['operation']
        and active['requested_wall_seconds']==1800 and request['compute_wall_seconds']==MAX_COMPUTE_SECONDS,'fixed_budget_and_checkpoint_binding_required')
    require(request['predecessor_progress']==active['predecessor_progress'],'latest_durable_progress_required')
    predecessor=value['predecessor']
    require((predecessor is None)==(active['predecessor_sha256'] is None),'explicit_checkpoint_predecessor_required')
    if predecessor is not None:
        require(type(predecessor) is dict and set(predecessor)=={'folder','pointer_sha256','payload_sha256'}
            and predecessor['payload_sha256']==active['predecessor_sha256']
            and Path(predecessor['folder']).is_relative_to(ROOT/'dinov3-L-train-v1'/registration['run_id'])
            and Path(predecessor['folder']).name==value['phase'],'same_phase_latest_pointer_required')
    require(dict(spec.command.readonly_file_pins).get(str(cwd/'L-capability-proof.json'))==CAPABILITY_PROOF_SHA,'actual_L_capability_required')
    capability=json.loads(read(cwd/'L-capability-proof.json',32768,CAPABILITY_PROOF_SHA))
    require(capability['state']=='pretrained_L_capability_recovered_by_separate_postexit_CPU_audit_v1'
        and capability['cleanup_verified'] is True and capability['candidate_TRAIN_or_accuracy_qualified'] is False,
        'capability_is_not_accuracy_qualification')
    require(dict(spec.command.readonly_file_pins).get(str(cwd/'CPU-resume-proof.json'))==RESUME_PROOF_SHA,'actual_CPU_restore_proof_required')
    resume_proof=json.loads(read(cwd/'CPU-resume-proof.json',32768,RESUME_PROOF_SHA))
    require(resume_proof['state']=='retained_frozen_OS_full_resume_and_next_update_verified'
        and resume_proof['frozen_cleanup_validator_verified'] is True and resume_proof['saved_optimizer_head_rng_cursor_exact'] is True
        and resume_proof['next_update_exact'] is True and resume_proof['actual_optimizer_calls']==3
        and resume_proof['actual_forward_backward_microbatches']==24 and resume_proof['pretrained_L_7B_TRAIN_or_accuracy_qualified'] is False,
        'CPU_tiny_restore_not_L_CUDA_or_accuracy_proof')
    if monitor is not None and (cwd/'dinov3-L-TRAIN-result.json').exists():
        postexit_checkpoint(spec,value,request,p,guard,monitor)
    return value

def postexit_checkpoint(spec,approval,request,packages,guard,monitor):
    """Use the existing guardian CPU monitor and FD hasher, never Torch."""
    require(isinstance(monitor,guard.TrainingAuditMonitor),'actual_guardian_postexit_monitor_required')
    cwd=Path(spec.cwd);quiet=json.loads(read(cwd/'quiescence-binding.json',65536));worker=quiet['worker']
    expected_key=tuple(worker[k] for k in ('pid','uid','start_ticks'))
    try:live=guard.read_identity(worker['pid'])
    except (FileNotFoundError,ProcessLookupError):live=None
    require(live is None or live.key!=expected_key,'original_worker_must_have_exited_before_checkpoint_audit')
    raw=read(cwd/'dinov3-L-TRAIN-result.json',128*1024);result=json.loads(raw)
    contract=packages['dinov3_L_train_contract_v2'];state=packages['dinov3_L_train_state_v1']
    plan=approval['registration']['phases'][approval['phase']]
    require(result['job_id']==spec.job_id and result['scope']==SCOPE and result['run_id']==approval['training_run_id']
        and result['phase']==approval['phase'] and result['binding']==request['source_binding']
        and result['saved_reloaded_all_state_equal'] is True and result['DEV_used'] is False,'same_run_phase_worker_result_required')
    progress=contract._normalized(result['progress'],plan)
    delta=progress['optimizer_steps']-request['predecessor_progress']['optimizer_steps']
    require((delta==0 and progress['complete'] and request['operation']=='finalize') or
        request['operation']=='fit' and 0<delta<=request['max_updates'],'same_attempt_bounded_progress_required')
    phase_folder=ROOT/'dinov3-L-train-v1'/approval['training_run_id']/approval['phase'];selected=result['selected_checkpoint']
    require(selected['pointer_path']==str(phase_folder/'latest.checkpoint.json'),'exact_same_phase_pointer_required')
    protocol=state.transport_namespace(cwd/'fixed-source/mnc_harness/adapters/dfine_worker_v5.py',plan,contract)
    fresh=protocol.resolve_training_checkpoint(phase_folder/'latest.checkpoint.json',expected_binding=request['source_binding'],
        expected_settings_sha256=contract.digest(contract._head().SETTINGS),expected_pointer_sha256=selected['pointer_sha256'],verify_payload=False)
    require({k:v for k,v in fresh.items() if k!='payload_bytes_reverified'}==
        {k:v for k,v in selected.items() if k!='payload_bytes_reverified'} and fresh['receipt']['cursor']==progress['next_cursor']
        and fresh['receipt']['updates']==progress['optimizer_steps'] and fresh['receipt']['committed_exposures']==progress['tile_forwards'],
        'immutable_selected_generation_receipt_changed')
    started=time.monotonic();proof={}
    for name,path,pin,size_limit in [('resume',Path(fresh['path']),fresh['sha256'],256*1024**2),
        ('forward_journal',cwd/'TRAIN-observed-forward-journal.jsonl',result['forward_journal']['sha256'],4*1024**2)]:
        before=guard._runtime_stat(path,UID);require(0<before.st_size<=size_limit,'bounded_owned_checkpoint_required')
        require(guard._runtime_hash(path,UID,before,monitor=monitor)==pin,'actual_postexit_payload_SHA_changed')
        proof[name]={'path':str(path),'sha256':pin,'bytes':before.st_size,'stat_key':list(key(before))}
    final=result['final_head']
    require((final is not None)==progress['complete'],'complete_phase_head_artifact_required')
    if final is not None:
        path=cwd/'TRAIN-final-head.pth';require(final['path']==str(path) and final['weights_only_CPU_reload_verified'] is True
            and final['backbone_sha256']==state.BACKBONE_SHA,'exact_completed_phase_head_required')
        before=guard._runtime_stat(path,UID);require(0<before.st_size<=64*1024**2,'bounded_trained_head_required')
        require(guard._runtime_hash(path,UID,before,monitor=monitor)==final['sha256'],'actual_postexit_head_SHA_changed')
        proof['final_head']={'path':str(path),'sha256':final['sha256'],'bytes':before.st_size,'stat_key':list(key(before))}
    value={'schema_version':1,'purpose':'DINO_L_same_phase_immutable_checkpoint_postexit_full_SHA_v1','job_id':spec.job_id,
        'run_id':approval['training_run_id'],'phase':approval['phase'],'source_binding':request['source_binding'],
        'worker_result_sha256':sha(raw),'selected_pointer_sha256':selected['pointer_sha256'],'progress':progress,
        'files':proof,'original_worker_key_absent':True,'third_party_packages_imported':False,'GPU_used':False,
        'hash_wall_seconds':time.monotonic()-started,'guardian_monitor_checks':monitor.check_count}
    target=cwd/'DINO-L-checkpoint-postexit.json'
    if target.exists():
        old=json.loads(read(target,65536));require(all(old[k]==value[k] for k in value if k not in ('hash_wall_seconds','guardian_monitor_checks')),
            'existing_checkpoint_postexit_proof_changed')
    else:immutable(target,value)


NO_WORKER_PROOF_SHA='8e65d9f8ed019634a0bd69dc6bfbe8c3f3c01cce7f79686928f153c3e9c10c31'
NO_WORKER_PROOF_CANONICAL_SHA='46ab331bda97f33599408e6a4e080eabcd3f22675f9d81d72779274547584710'
FAILED_JOB='00000000-0000-4000-8000-d578005dab6f'
FAILED_RUN='00000000-0000-4000-8000-bcd81b68f633'
FAILED_OUTER_SHA='7d6db51c39ba82d5771cfa90a532f390e37ba201436d1970020e96c30c5eebca'
FAILED_STAGE_SHA='625eda7b201d494f287b36d9d6e25ad49d6c1731c1479d8215f66ec954868585'
FAILED_REGISTRATION_SHA='b96b5ecc4d083aaf15d67bfe399538e74dc4268655f198a5f28ca8e706da48d7'
FAILED_OWNER_SHA='bd13c6d4ddf01b3deedf656e8eb6971460634aac8747472acfa8f6d928adfd8a'
FAILED_COST=3.9219999999913853

def known_no_worker_failure(ledger,run_id,proof):
    try:
        rows=ledger['attempts'];old=rows[0]
        require(run_id==FAILED_RUN and ledger['run_id']==FAILED_RUN and ledger['registration_sha256']==FAILED_REGISTRATION_SHA and len(rows) in (1,2)
            and ledger['chunks_reserved']==len(rows) and ledger['elapsed_wall_seconds']==FAILED_COST
            and all(value is None for value in ledger['tips'].values())
            and old['attempt_id']==FAILED_JOB and old['phase']=='final' and old['operation']=='fit' and old['owner_sha256']==FAILED_OWNER_SHA
            and old['max_updates']==1 and old['requested_wall_seconds']==1800
            and old['status']=='finished' and old['outcome']=='failed' and old['cleanup_verified'] is True
            and old['elapsed_wall_seconds']==FAILED_COST and old['report_sha256']==FAILED_OUTER_SHA
            and old['progress'] is None and old['checkpoint_sha256'] is None and old['predecessor_sha256'] is None
            and old['predecessor_progress']=={'optimizer_steps':0,'tile_forwards':0,'next_cursor':{'epoch':0,'index':0},'complete':False},
            'exact_preserved_failed_zero_progress_attempt_required')
        require((len(rows)==1 and ledger['active'] is None) or (len(rows)==2 and rows[1]['status']=='reserved'
            and rows[1]['phase']=='final' and rows[1]['operation']=='fit' and rows[1]['max_updates']==1
            and rows[1]['predecessor_sha256'] is None and rows[1]['predecessor_progress']==old['predecessor_progress']
            and ledger['active']['attempt_id']==rows[1]['attempt_id']), 'only_first_actual_update_after_no_start_allowed')
        require(sha(canonical(proof))==NO_WORKER_PROOF_CANONICAL_SHA and proof['state']=='exact_failed_L_preworker_unit_and_process_absence_verified'
            and proof['job_id']==FAILED_JOB and proof['run_id']==FAILED_RUN and proof['original_stage_sha256']==FAILED_STAGE_SHA
            and proof['original_outer_sha256']==FAILED_OUTER_SHA and proof['SSH_closed'] is True and proof['signals_sent'] is False
            and proof['original_failure_cost_and_bad_spec_unchanged'] is True and proof['corrected_manifest_witness_not_relabelled_original_source_closure'] is True
            and type(proof['TRAIN_new_steps_or_exposures']) is int and proof['TRAIN_new_steps_or_exposures']==0 and len(proof['observations'])==2,
            'exact_two_fresh_no_worker_root_proof_required')
        times=[];boot=None
        for audit in proof['observations']:
            snap=audit['snapshot'];require(audit['unit_inactive'] is True and audit['unit_state']=='inactive' and audit['unit_load_state']=='not-found'
                and audit['receipt'] is None and audit['cgroup_members'] is None and audit['owned_cwd_processes']==[] and audit['proc_scan_complete'] is True
                and audit['worker_ready_exists'] is False and all(audit[k] is None for k in ('cuda_result','runtime_receipt','allocator_receipt'))
                and audit['source_pins_unchanged'] is True and audit['corrected_metadata_witness_only_original_bad_spec_unchanged'] is True
                and snap['gpu_telemetry_complete'] is True and 0<=audit['observed_monotonic']-snap['observed_monotonic']<=2,
                'actual_no_worker_absence_observation_required')
            require(boot is None or boot==snap['boot_id'],'same_boot_no_worker_proof_required');boot=snap['boot_id']
            times.append((audit['observed_monotonic'],snap['observed_monotonic']))
        require(times[1][0]>times[0][0] and times[1][1]>times[0][1],'two_distinct_no_worker_observations_required')
        return True
    except (KeyError,ValueError,TypeError,IndexError):return False

def claim_chunk(spec,approval,*,guard,identity_reader=None):
    """Independent immutable attempt claim; a crash leaves a persistent hold."""
    identity=(identity_reader or guard.read_identity)(os.getpid())
    require(identity.uid==UID and identity.cwd==spec.cwd and identity.cgroup.endswith('/'+spec.unit),'claim_owner_unverified')
    area=ROOT/'dinov3-L-train-v1';run=area/approval['training_run_id']
    for folder in (area,run,run/'claims'):
        if not folder.exists():folder.mkdir(mode=0o700)
        private(folder,directory=True)
    lock=run/'reservation.lock';fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);locked=os.fstat(fd)
    try:
        os.write(fd,canonical({'guardian':asdict(identity),'job_id':spec.job_id}));os.fsync(fd)
        active=run/'active-claim.json';prior=approval['previous_claim']
        if active.exists():
            require(type(prior) is dict and set(prior)=={'path','sha256','terminal_report_sha256'},'verified_prior_claim_required')
            previous=json.loads(read(active,65536,prior['sha256']))
            require(prior['path']==str(run/'claims'/(previous['job_id']+'.json'))
                and json.loads(read(prior['path'],65536,prior['sha256']))==previous
                and previous['training_run_id']==approval['training_run_id'] and previous['chunk_index']+1==approval['chunk_index'],
                'actual_latest_claim_required')
            # The parent stages the exact finished prior receipt. Its two typed
            # cleanup proofs are revalidated before another claim can replace it.
            terminal=json.loads(read(Path(spec.cwd)/'previous-terminal.json',4*1024**2,prior['terminal_report_sha256']))
            require(terminal['job_id']==previous['job_id'] and terminal['cleanup_verified'] is True and terminal['ssh_connection_closed'] is True
                and len(terminal['audits'])==2,'verified_prior_terminal_required')
            for audit in terminal['audits']:
                receipt=audit['receipt'];require(audit['unit_inactive'] is True and audit['guardian_identity_absent'] is True
                    and receipt['worker_cleanup_verified'] is True and receipt['remaining_worker_processes']==receipt['remaining_owned_gpu_processes']==0,
                    'two_prior_owned_absences_required')
        else:
            if approval['chunk_index']==0:require(prior is None,'fresh_claim_has_no_predecessor')
            else:
                pin=dict(spec.command.readonly_file_pins).get(spec.cwd+'/known-no-worker-proof.json')
                require(pin==NO_WORKER_PROOF_SHA and prior is None and approval['chunk_index']==1,'exact_known_preworker_failure_required')
                proof=json.loads(read(Path(spec.cwd)/'known-no-worker-proof.json',128*1024,NO_WORKER_PROOF_SHA))
                require(known_no_worker_failure(approval['ledger'],approval['training_run_id'],proof),'known_failed_row_cost_and_absence_required')
        record={'schema_version':1,'scope':SCOPE,'job_id':spec.job_id,'training_run_id':approval['training_run_id'],
            'chunk_index':approval['chunk_index'],'phase':approval['phase'],'approval_sha256':spec.command.training_approval_pin[1],
            'ledger_sha256':approval['ledger_sha256'],'predecessor':approval['predecessor'],'guardian':asdict(identity),'previous_claim':prior}
        immutable(run/'claims'/(spec.job_id+'.json'),record)
        temporary=run/(spec.job_id+'.active.tmp');immutable(temporary,record);os.replace(temporary,active)
        return record
    finally:
        os.close(fd);now=private(lock)
        require((now.st_dev,now.st_ino)==(locked.st_dev,locked.st_ino),'own_reservation_lock_changed');lock.unlink()

def require_claim(spec,*,guard):
    approval=validate_approval(spec,guard=guard);run=ROOT/'dinov3-L-train-v1'/approval['training_run_id']
    raw=read(run/'active-claim.json',65536);claim=json.loads(raw)
    require(read(run/'claims'/(spec.job_id+'.json'),65536,sha(raw))==raw
        and claim['job_id']==spec.job_id and claim['approval_sha256']==spec.command.training_approval_pin[1]
        and claim['training_run_id']==approval['training_run_id'] and claim['phase']==approval['phase']
        and claim['chunk_index']==approval['chunk_index'] and claim['ledger_sha256']==approval['ledger_sha256'],
        'actual_latest_owned_claim_required')
    observed=guard.read_identity(claim['guardian']['pid'])
    require(asdict(observed)==claim['guardian'] and observed.uid==UID and observed.cwd==spec.cwd
        and observed.cgroup.endswith('/'+spec.unit),'claim_guardian_identity_changed')

class BoundaryStop(Exception):pass

def publication_decision(*,steps,baseline_steps,last_published_steps,phase_complete,max_updates,now,entered,last_published_at):
    """Durability policy only; caller has already validated a complete accumulation."""
    require(all(type(v) is int for v in (steps,baseline_steps,last_published_steps,max_updates))
        and 0<=baseline_steps<=last_published_steps<=steps and max_updates>0 and type(phase_complete) is bool
        and all(type(v) in (int,float) for v in (now,entered,last_published_at))
        and entered<=last_published_at<=now,'monotonic_completed_boundary_required')
    stop=phase_complete or steps-baseline_steps>=max_updates or now-entered>=MAX_COMPUTE_SECONDS
    return {'stop':stop,'publish':stop or steps-last_published_steps>=25 or now-last_published_at>=120}

def run_entrypoint(spec,*,guard,torch,protocol):
    """Called by the unchanged shared_training guardian after allocator setup."""
    entered=time.monotonic();approval=validate_approval(spec,guard=guard);cwd=Path(spec.cwd);p=packages(spec)
    head,contract,state,typed=(p[n] for n in ('dinov3_detection_candidate','dinov3_L_train_contract_v2','dinov3_L_train_state_v1','dfine_checkpoint_migration'))
    pins=dict(spec.command.readonly_file_pins);request=json.loads(read(cwd/'train-request.json',128*1024,approval['request_sha256']))
    binding=json.loads(read(cwd/'quiescence-binding.json',65536));protocol.binding(binding)
    own=guard.read_identity(os.getpid());guardian=guard.read_identity(binding['guardian_key'][0])
    require(binding['job_id']==spec.job_id and binding['cwd']==spec.cwd and binding['gpu_uuid']==spec.gpu_uuid
        and binding['profile_sha256']==spec.command.quiescence_profile_pin[1] and binding['policy_sha256']==spec.policy.fingerprint
        and binding['worker']=={k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid')} and own.pid==own.pgid and own.uid==UID
        and own.cwd==spec.cwd and guardian.cwd==spec.cwd and guardian.cgroup==own.cgroup and list(guardian.key)==binding['guardian_key'],
        'actual_worker_guardian_quiescence_binding_required')
    def write_once(name,value):
        require(re.fullmatch(r'quiescence-(?:compute-finished|ack-[0-9]{6})\.json',name) is not None,'quiet_output_name_changed');immutable(cwd/name,value)
    def optional(name):
        require(re.fullmatch(r'quiescence-release-[0-9]{6}\.json',name) is not None,'quiet_release_name_changed')
        try:return json.loads(read(cwd/name,65536))
        except FileNotFoundError:return None
    pacer=protocol.WorkerPacer(binding,write_once=write_once,read_optional=optional,synchronize=torch.cuda.synchronize)
    pacer.boundary('initializing',force=True);pacer.boundary('cpu_maintenance',force=True)
    manifest=json.loads(read(ASSET_ROOT/'train/train-manifest.json',512*1024,MANIFEST_SHA))
    groups=json.loads(read(cwd/'TRAIN-groups.json',128*1024,GROUPS_SHA));contract._validate_inputs(manifest,groups)
    plan=contract.phase_plan(manifest['samples'],groups,approval['phase']);require(plan==approval['registration']['phases'][approval['phase']],'fixed_phase_schedule_changed')
    samples=deepcopy(manifest['samples'])
    for sample in samples:
        path=Path(sample['image_path']);require(path==ASSET_ROOT/'train/inputs'/(sample['sample_id']+'.image'),'TRAIN_photo_root_changed')
    loader=module(cwd/'fixed-offline-loader.py',LOADER_SHA,'_DINO_L_train_offline_loader')
    require(pins.get(str(cwd/'fixed-offline-loader.py'))==LOADER_SHA,'registered_loader_required')
    import torchvision,transformers,safetensors
    from PIL import Image
    require(torch.__version__=='2.9.1+cu128' and torchvision.__version__=='0.24.1+cu128' and transformers.__version__=='4.56.0','fixed_GPU_packages_required')
    run=ROOT/'dinov3-L-train-v1'/approval['training_run_id'];phase_folder=run/approval['phase']
    if not phase_folder.exists():phase_folder.mkdir(mode=0o700)
    private(phase_folder,directory=True)
    protocol_store=state.transport_namespace(cwd/'fixed-source/mnc_harness/adapters/dfine_worker_v5.py',plan,contract,
        stage=lambda name:pacer.boundary('cpu_maintenance'))
    store=state.PhaseStore(phase_folder,protocol_store,request['source_binding'],head.digest(head.SETTINGS),plan,contract,torch,typed,head,
        monitor=lambda:pacer.boundary('cpu_maintenance'))
    resume=None;selected=None;prior=request['predecessor']
    if prior is not None:
        selected=store.selected(expected_pointer_sha256=prior['pointer_sha256']);require(selected['sha256']==prior['payload_sha256'],'selected_latest_payload_changed')
        resume,progress=store.read(selected);require(progress==request['predecessor_progress'],'restored_progress_changed')
    elif (phase_folder/'latest.checkpoint.json').exists():require(False,'unclaimed_existing_checkpoint_forbidden')
    baseline_steps=request['predecessor_progress']['optimizer_steps'];published=[None];last_publish=[time.monotonic()]
    journal_path=cwd/'TRAIN-observed-forward-journal.jsonl';journal_fd=os.open(journal_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    observations={'forward_started':0,'forward_completed':0,'committed_optimizer_updates':baseline_steps};journal_bytes=[0]
    def journal(event):
        raw=canonical(event)+b'\n';require(journal_bytes[0]+len(raw)<=4*1024**2,'bounded_exposure_journal_required')
        require(os.write(journal_fd,raw)==len(raw),'complete_observation_write_required');os.fsync(journal_fd);journal_bytes[0]+=len(raw)
    journal({'event':'chunk_started','phase':approval['phase'],'durable_optimizer_updates_before':baseline_steps})
    status='completed_accumulation_chunk';training_evidence=None;model=encoder=None;final_head=None
    with loader.retain_assets(request['asset_dir'],lambda:pacer.boundary('cpu_maintenance')) as lease:
        pacer.boundary('initializing',force=True)
        encoder,backbone=loader.load_L(torch,transformers,safetensors,request['asset_dir'],lease=lease,monitor=lambda:pacer.boundary('initializing'))
        model=head.build_model(torch,torchvision,encoder,CANDIDATE,backbone_sha256=backbone['source_weight_sha256'],device='cuda')
        def started(module,args):
            observations['forward_started']+=1;journal({'event':'forward_started','sequence':observations['forward_started']})
        def finished(module,args,result):
            observations['forward_completed']+=1;journal({'event':'forward_completed','sequence':observations['forward_completed']})
        pre=model.register_forward_pre_hook(started);post=model.register_forward_hook(finished)
        def checkpoint(meta,capture):
            progress=contract.validate_progress(meta,plan);steps=progress['optimizer_steps'];observations['committed_optimizer_updates']=steps
            journal({'event':'completed_accumulation','optimizer_steps':steps,'tile_forwards':progress['tile_forwards'],'cursor':progress['next_cursor']})
            decision=publication_decision(steps=steps,baseline_steps=baseline_steps,
                last_published_steps=published[0]['progress']['optimizer_steps'] if published[0] else baseline_steps,
                phase_complete=progress['complete'],max_updates=request['max_updates'],now=time.monotonic(),entered=entered,last_published_at=last_publish[0])
            if decision['publish']:
                pacer.boundary('training',force=True);captured=capture();torch.cuda.synchronize();pacer.boundary('cpu_maintenance',force=True)
                published[0]=store.publish(meta,lambda:captured);last_publish[0]=time.monotonic()
                if decision['stop']:raise BoundaryStop()
                pacer.boundary('training',force=True)
        try:
            pacer.boundary('training',force=True)
            if resume is not None and request['predecessor_progress']['complete']:
                training_evidence=state.finalize_completed_state(resume,model,plan,contract,torch,typed,head,monitor=lambda:pacer.boundary('training'))
                status='completed_phase_finalized_without_optimizer_step'
            else:
                try:training_evidence=head.fit_phase(torch,Image,model,samples,groups,held_out_fold=plan['held_out_fold'],resume=resume,
                    checkpoint=checkpoint,monitor=lambda:pacer.boundary('training'),device='cuda')
                except BoundaryStop:pass
            require(all(not v.requires_grad and v.grad is None for v in encoder.parameters()),'frozen_backbone_gradients_required')
        finally:pre.remove();post.remove();os.close(journal_fd)
        if published[0] is not None:selected=published[0]['selected'];progress=published[0]['progress']
        else:progress=request['predecessor_progress']
        require(selected is not None and (progress['optimizer_steps']>baseline_steps or progress['complete']),'no_new_durable_progress')
        if progress['complete']:
            pacer.boundary('cpu_maintenance',force=True);completed,_=store.read(selected)
            pacer.boundary('training',force=True)
            training_evidence=state.finalize_completed_state(completed,model,plan,contract,torch,typed,head,monitor=lambda:pacer.boundary('training'))
            final_head=head.save_head(torch,model,cwd/'TRAIN-final-head.pth',backbone_sha256=backbone['source_weight_sha256'],training_evidence=training_evidence)
            del completed
        peak_allocated=torch.cuda.max_memory_allocated(0);peak_reserved=torch.cuda.max_memory_reserved(0)
        del model,encoder,resume;torch.cuda.empty_cache();pacer.boundary('cpu_maintenance',force=True)
        assets_after=loader.verify_retained_after(lease,lambda:pacer.boundary('cpu_maintenance'))
        pacer.boundary('training',force=True);pacing=pacer.evidence()
        write_once('quiescence-compute-finished.json',{'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1',
            'binding':binding,'last_release':pacing['last_release'],'no_more_gpu_launches':True})
        # No Torch/CUDA call after the finished marker.
        immutable(cwd/'dinov3-L-TRAIN-result.json',{'schema_version':1,'state':status,'job_id':spec.job_id,'scope':SCOPE,
            'run_id':approval['training_run_id'],'phase':approval['phase'],'binding':request['source_binding'],'progress':progress,
            'selected_checkpoint':selected,'saved_reloaded_all_state_equal':True,'observations':observations,
            'forward_journal':{'path':str(journal_path),'bytes':journal_path.stat().st_size,'sha256':sha(read(journal_path,4*1024**2))},
            'peak_allocated_bytes':peak_allocated,'peak_reserved_bytes':peak_reserved,'pacing':pacing,'bulk_asset_FD_proof':assets_after,
            'worker_wall_seconds':time.monotonic()-entered,'compute_budget_seconds':MAX_COMPUTE_SECONDS,'new_durable_optimizer_updates':progress['optimizer_steps']-baseline_steps,
            'training_evidence':training_evidence,'final_head':final_head,'no_more_GPU_launches':True,'backbone_gradients_absent':True,
            'uncommitted_forward_tail_is_observation_not_committed_TRAIN':True,'DEV_used':False,'candidate_TRAIN_or_accuracy_qualified':False})
    return 0
