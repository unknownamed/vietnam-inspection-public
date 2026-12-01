"""CPU-only exact483 checkpoint audit. No model, training, image or CUDA work."""
from __future__ import annotations
import argparse,hashlib,json,os,random,sys,time
from pathlib import Path
from types import ModuleType

PURPOSE='DINO_L_failed_pressure_exact483_CPU_state_audit_v1'
FAILED_JOB='00000000-0000-4000-8000-49bbb11ae307'
RUN='00000000-0000-4000-8000-bcd81b68f633'
PAYLOAD='8e8a732904136b520335ed7d8ebd36e84bb230fc4fc2fae6947dc336670af320'
POINTER='1aa7f9fbccc890aba268ce39735df976f66beb0dde9ccc42a017cb6d419bd02c'
OLD_WORKER_SHA='26143050faf33f2e89703edb52503f5714ce84860e40f0175e384ec671697417'
CPU_GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
ROOT=Path('/tmp/mnc-harness-1015')

def require(ok,code):
    if ok is not True:raise ValueError('DINO_L_483_'+code)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def load(path,expected,name):
    raw=Path(path).read_bytes();require(sha(raw)==expected,'fixed_source_changed')
    m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m

def journal_summary(raw,progress):
    require(type(raw) is bytes and 0<len(raw)<=4*1024**2,'bounded_original_journal_required')
    lines=raw.splitlines(keepends=True);trailing=b'';started=completed=0;last=426;events=0
    for i,line in enumerate(lines):
        if not line.endswith(b'\n'):
            require(i==len(lines)-1,'only_terminal_partial_line_allowed');trailing=line;break
        row=json.loads(line);events+=1;kind=row.get('event')
        if events==1:require(kind=='chunk_started','original_journal_header_required')
        if kind=='chunk_started':require(events==1 and row['phase']=='final' and row['durable_optimizer_updates_before']==426,'original_journal_origin_changed')
        elif kind=='forward_started':
            require(row['sequence']==started+1 and started==completed,'ordered_single_forward_required');started+=1
        elif kind=='forward_completed':
            require(row['sequence']==completed+1 and started==completed+1,'matching_forward_completion_required');completed+=1
        elif kind=='completed_accumulation':
            n=row['optimizer_steps'];expected=(n//533)*4257+min((n%533)*8,4257)
            require(n==last+1 and started==completed and row['tile_forwards']==expected==3408+completed,'ordered_accumulation_required');last+=1
        else:require(False,'unknown_original_journal_event')
    durable=progress['tile_forwards']-3408
    require(events>0 and progress=={'optimizer_steps':483,'next_cursor':{'epoch':0,'index':3864},'tile_forwards':3864,'complete':False}
        and completed>=durable and last>=483,'journal_must_cover_durable483')
    return {'sha256':sha(raw),'bytes':len(raw),'complete_events':events,'forward_started':started,'forward_completed':completed,
        'last_observed_completed_optimizer_update':last,'durable_optimizer_update':483,'durable_new_forward_count':durable,
        'exposed_after_durable_started_lower_bound':started-durable,'exposed_after_durable_completed_lower_bound':completed-durable,
        'uncommitted_completed_optimizer_updates':last-483,'partial_trailing_bytes':len(trailing),'partial_trailing_sha256':sha(trailing) if trailing else None,
        'exposure_tail_not_claimed_committed_training':True,'tail_may_be_seen_again_after_resume_and_history_is_preserved':True}

def validate_cpu_state(torch,saved):
    """Inspect serialized AdamW/RNG without restoring it or constructing a model."""
    optimizer=saved['optimizer'];require(type(optimizer) is dict and set(optimizer)=={'state','param_groups'}
        and type(optimizer['param_groups']) is list and len(optimizer['param_groups'])==1,'one_saved_AdamW_group_required')
    group=optimizer['param_groups'][0];ids=group['params'];require(type(ids) is list and len(set(ids))==len(ids) and bool(ids)
        and set(optimizer['state'])==set(ids) and len(ids)==len(saved['head']) and group['weight_decay']==.01 and group['betas']==(.9,.999)
        and group['eps']==1e-8 and 0<group['lr']<=.0003,'fixed_AdamW_state_required')
    steps=[]
    for identity,parameter in zip(ids,saved['head'].values()):
        entry=optimizer['state'][identity];require(set(entry)=={'step','exp_avg','exp_avg_sq'},'AdamW_moment_inventory_changed')
        for name in ('exp_avg','exp_avg_sq'):
            tensor=entry[name];require(isinstance(tensor,torch.Tensor) and tensor.device.type=='cpu' and tensor.dtype==torch.float32
                and tuple(tensor.shape)==tuple(parameter.shape) and bool(torch.isfinite(tensor).all()),'finite_typed_CPU_AdamW_moment_required')
        step=entry['step'];require(isinstance(step,torch.Tensor) and step.device.type=='cpu' and step.dtype==torch.float32
            and step.numel()==1 and bool(torch.isfinite(step).all()),'CPU_AdamW_step_required')
        n=step.item();require(type(n) in (int,float) and int(n)==n and 0<n<=483,'bounded_observed_AdamW_step_required');steps.append(int(n))
    generator=torch.Generator(device='cpu');generator.set_state(saved['torch_rng']);require(torch.equal(generator.get_state(),saved['torch_rng']),'CPU_RNG_payload_invalid')
    generator_python=random.Random();generator_python.setstate(saved['python_rng']);require(generator_python.getstate()==saved['python_rng'],'Python_RNG_payload_invalid')
    return {'AdamW_parameter_states':len(ids),'AdamW_step_min':min(steps),'AdamW_step_max':max(steps),
        'Python_and_Torch_CPU_RNG_payloads_validated':True,'CUDA_RNG_serialized_bytes_preserved_only':True,'CUDA_RNG_restored_or_tested':False}

def main(argv=None):
    parser=argparse.ArgumentParser();parser.add_argument('--request-sha256',required=True);args=parser.parse_args(argv);cwd=Path.cwd();began=time.monotonic()
    require(os.getuid()==1015 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and cwd.parent==ROOT
        and os.environ.get('CUDA_VISIBLE_DEVICES')=='-1' and len(os.sched_getaffinity(0))==4 and os.getpriority(os.PRIO_PROCESS,0)==19,'owned_CPU_only_controls_required')
    require(Path('/proc/self/cgroup').read_text().strip().split(':',2)[-1].endswith('/mnc-harness-'+cwd.name+'.service'),'owned_CPU_cgroup_required')
    helper=load(cwd/'lab_guard.py',CPU_GUARD_SHA,'_483_fixed_CPU_guard');old=load(cwd/'original-worker.py',OLD_WORKER_SHA,'_483_fixed_original_worker')
    request=json.loads(old.read(cwd/'request.json',128*1024,args.request_sha256));require(request['purpose']==PURPOSE and request['job_id']==cwd.name
        and request['failed_job_id']==FAILED_JOB and request['run_id']==RUN and request['pointer_sha256']==POINTER
        and request['payload_sha256']==PAYLOAD,'exact_failed_attempt_and483_required')
    checks=[0]
    def monitor():checks[0]+=1;require(time.monotonic()-began<=500,'CPU_state_audit_deadline')
    def absence():
        for identity in request['original_owned_keys']:
            try:current=helper.read_process_key(identity[0])
            except (FileNotFoundError,ProcessLookupError):continue
            require(list(current)!=identity,'original_process_still_present')
        reader=helper.NvmlReader()
        try:snapshot=helper.read_resources(reader)
        finally:reader.close()
        require(snapshot.gpu_telemetry_complete is True and not any([p.pid,p.uid,p.start_ticks] in request['original_owned_keys'] for p in snapshot.gpu_processes),'original_GPU_process_present')
        return {'observed_monotonic':time.monotonic(),'original_owned_keys_absent':True,'GPU_telemetry_complete':True,'remaining_original_GPU_processes':0}
    before=absence();spec=helper._load_spec(cwd/'spec.json');p=old.packages(spec)
    head,contract,state,typed=(p[k] for k in ('dinov3_detection_candidate','dinov3_L_train_contract_v2','dinov3_L_train_state_v1','dfine_checkpoint_migration'))
    import torch
    torch.set_num_threads(4);require(torch.__version__=='2.9.1+cu128' and torch.version.cuda=='12.8'
        and Path(torch.__file__).absolute()==Path(spec.command.runtime_registration.root)/'site/torch/__init__.py'
        and not torch.cuda.is_initialized(),'fixed_CPU_only_Torch_required')
    phase=request['phase_plan'];transport=state.transport_namespace(cwd/'fixed-source/mnc_harness/adapters/dfine_worker_v5.py',phase,contract)
    folder=ROOT/'dinov3-L-train-v1'/RUN/'final';store=state.PhaseStore(folder,transport,request['source_binding'],head.digest(head.SETTINGS),phase,contract,torch,typed,head,monitor=monitor)
    started=time.monotonic();selected=store.selected(expected_pointer_sha256=POINTER);require(selected['sha256']==PAYLOAD and selected['bytes']==101025995,'exact_latest483_payload_required')
    saved,progress=store.read(selected);inspection=validate_cpu_state(torch,saved);audit_seconds=time.monotonic()-started
    journal_path=ROOT/FAILED_JOB/'TRAIN-observed-forward-journal.jsonl';raw=old.read(journal_path,4*1024**2);journal=journal_summary(raw,progress)
    final=transport.resolve_training_checkpoint(folder/'latest.checkpoint.json',expected_binding=request['source_binding'],
        expected_settings_sha256=head.digest(head.SETTINGS),expected_pointer_sha256=POINTER,verify_payload=False)
    require(final['sha256']==PAYLOAD and final['receipt']==selected['receipt'],'latest483_metadata_changed_during_audit')
    after=absence();require(after['observed_monotonic']>before['observed_monotonic'] and not torch.cuda.is_initialized(),'two_fresh_absences_and_no_CUDA_required')
    result={'schema_version':1,'state':PURPOSE,'job_id':cwd.name,'request_sha256':args.request_sha256,'failed_job_id':FAILED_JOB,'run_id':RUN,
        'original_failure_report_sha256':request['original_failure_report_sha256'],'source_binding':request['source_binding'],'progress':progress,'selected_checkpoint':selected,
        'all_saved_state_fingerprint':saved['state_fingerprint'],'head_fingerprint':head.state_fingerprint(saved['head']),'inspection':inspection,
        'journal':journal,'original_absences':[before,after],'checkpoint_state_validation_seconds':audit_seconds,'worker_wall_seconds':time.monotonic()-began,
        'monitor_checks':checks[0],'third_party_package_imported':True,'weights_only_CPU_deserialized':True,'model_constructed':False,'optimizer_steps_performed':0,
        'GPU_used':False,'CUDA_initialized':False,'original_files_modified':False,'runtime_cost_is_in_guard_total_not_separately_timed':True}
    old.immutable(cwd/'receiver-done.json',result);return 0
if __name__=='__main__':raise SystemExit(main())
