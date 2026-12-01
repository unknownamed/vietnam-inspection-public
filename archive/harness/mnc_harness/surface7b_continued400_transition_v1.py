"""Finite existing-evaluation -> reviewed score -> necessary preparation bridge.

No runner selection, model load, SSH, retry, generated-code execution or scheduler.
The existing remote parent is observed read-only and is never terminated here.
"""
from pathlib import Path
import ctypes
import datetime
import hashlib
import json
import os
import stat
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT/'qa-output/surface7b-residual32-continued400-eval864-v1'
HERE = ROOT/'qa-output/surface7b-continued400-transition-v1'
PREPARE = 'tools/prepare-surface7b-residual32-continued400-GT-score-v1.py'
SCORER = 'tools/score-surface7b-residual32-continued400-eval864-v1.py'
OWNED = 'tools/run-owned-surface7b-residual32-continued400-GT-score-v1.py'
NEXT = 'tools/analyze-surface7b-continued400-next-preparation-v1.py'
SCORER_SHA = '464a14759d0e09cd52e5b3f0f68ec08266495709ae6666361f3ded57843dd017'


def require(value, code):
    if value is not True:
        raise ValueError('continued400_transition_'+code)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def pin(path, limit=16*1024**2):
    path = Path(path).resolve()
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_nlink == 1
            and 0 < before.st_size <= limit, 'bounded_regular_file')
    raw = path.read_bytes()
    after = path.lstat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns) ==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns), 'stable_file')
    return {'path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}


def checked(ref):
    actual = pin(ref['path'])
    require(actual == ref, 'exact_absolute_pin')
    return json.loads(Path(ref['path']).read_text(encoding='utf-8'))


def save(path, value):
    raw = (json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
    return pin(path)


def process_identity(pid):
    """Exact local parent metadata only; no command line, environment or kill."""
    from .process_runner import _WindowsApi
    api = _WindowsApi();kernel = api.kernel
    kernel.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong]
    kernel.OpenProcess.restype=ctypes.c_void_p
    handle=kernel.OpenProcess(0x1000,False,pid)
    if not handle:
        require(ctypes.get_last_error()==87,'parent_observation_access')
        return None
    try:
        from ctypes import wintypes
        created,exited,kernel_time,user_time=(wintypes.FILETIME() for _ in range(4))
        api.checked(kernel.GetProcessTimes(handle,ctypes.byref(created),ctypes.byref(exited),ctypes.byref(kernel_time),ctypes.byref(user_time)))
        code=wintypes.DWORD();api.checked(kernel.GetExitCodeProcess(handle,ctypes.byref(code)))
        return {'pid':pid,'owner_sid':api.owner_sid(handle),
                'process_created_filetime':(created.dwHighDateTime<<32)|created.dwLowDateTime,
                'active':code.value==259,'exit_code':None if code.value==259 else code.value}
    finally:
        kernel.CloseHandle(handle)


def parent_state(expected):
    actual=process_identity(expected['pid'])
    if actual is not None:
        require(all(actual[k]==expected[k] for k in ('pid','owner_sid','process_created_filetime')),'parent_identity_changed')
    return actual


def verify_closed(report, binding):
    require(report['job_id']==binding['evaluation_job_id'] and report['freeze']['sha256']==binding['evaluation_source_freeze']['sha256']
            and report['head_binding']['sha256']==binding['head_binding_sha256'], 'exact_existing_evaluation')
    require(report['state']=='complete_unscored' and report['exit_code']==0
            and report['cleanup_verified'] is report['source_post_verified'] is report['ssh_connection_closed'] is True
            and len(report['closed_maps'])==864 and len(report['audits'])==2, 'naturally_closed_864')
    for audit in report['audits']:
        receipt=audit['receipt']
        require(audit['unit_inactive'] is audit['guardian_identity_absent'] is audit['proc_scan_complete'] is audit['source_pins_unchanged'] is True
                and audit['cgroup_members']==audit['owned_cwd_processes']==[]
                and receipt['state']=='worker_succeeded' and receipt['worker_exit_code']==0
                and receipt['worker_cleanup_verified'] is True
                and receipt['remaining_worker_processes']==receipt['remaining_owned_gpu_processes']==0, 'two_empty_owned_audits')


def verify_score(completion, score, report_pin):
    require(completion['exit_code']==0 and completion['cleanup_verified'] is completion['source_post_verified'] is True
            and completion['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
            and completion['report']==report_pin and completion['score']==pin(EVAL/'Root-score-v1.json'), 'owned_score_closure')
    require(score['state']=='qualified_scored_after_local_training_and_remote_owned_cleanup'
            and score['report']==report_pin and score['trial']=='residual_MLP32_continued400'
            and score['actual_new_local_head_optimizer_updates']==200 and score['total_local_head_optimizer_steps']==400
            and score['new_head_evaluation_tiles']==864 and score['new_7B_loads']==score['new_backbone_forwards']==0
            and score['only_final400_evaluated'] is True and score['DEV_checkpoint_selection'] is False, 'exact400_original_score')


def source_check(binding):
    seen=set()
    for ref in binding['source_pins']:
        require(ref['path'] not in seen,'unique_source_pins');seen.add(ref['path']);checked_ref=pin(ref['path'])
        require(checked_ref==ref,'frozen_source_changed')
    for path in (ROOT/PREPARE,ROOT/SCORER,ROOT/OWNED,ROOT/NEXT,Path(__file__),ROOT/'tools/run-owned-surface7b-continued400-transition-v1.py',ROOT/'mnc_harness/process_runner.py',ROOT/'mnc_harness/__init__.py',ROOT/'qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py'):
        require(str(path.resolve()) in seen,'required_transition_source')
    require(pin(ROOT/SCORER)['sha256']==SCORER_SHA,'approved_scorer')
    checked(binding['evaluation_source_freeze'])


def run(binding_path, digest):
    binding_pin=pin(binding_path);require(binding_pin['sha256']==digest,'Root_binding_SHA');binding=checked(binding_pin)
    require(binding['review_state']=='Root_reviewed_frozen' and binding['purpose']=='finite_existing400_eval_to_score_to_preparation_v1','Root_review')
    source_check(binding);HERE.mkdir(exist_ok=True)
    report_path=Path(binding['evaluation_report_path']).resolve()
    require(report_path==EVAL/(binding['evaluation_job_id']+'.json'),'fixed_report_locator')
    save(HERE/'once-claim-v1.json',{'binding':binding_pin,'evaluation_job_id':binding['evaluation_job_id'],
        'created_UTC':now(),'no_retry_or_existing_ML_restart':True,'owner_pid':os.getpid()})
    ledger=HERE/'phase-cost-ledger-v1.jsonl';started=time.monotonic()
    result={'schema_version':1,'state':'failed_preserved_next_stopped','binding':binding_pin,'started_UTC':now(),
            'existing_evaluation_restarted':False,'new_model_operations':0,'phases':[],'full_independent_development_cycle_complete':False}
    def event(phase,state,**values):
        row={'UTC':now(),'phase':phase,'state':state,**values}
        with ledger.open('a',encoding='utf-8') as handle:
            handle.write(json.dumps(row,allow_nan=False)+'\n');handle.flush();os.fsync(handle.fileno())
    def boundary():
        require(not (HERE/'STOP').exists() and not (EVAL/'STOP').exists(),'STOP_ours_only')
    def command(phase,argv):
        boundary();source_check(binding)
        save(HERE/(phase+'-claim-v1.json'),{'UTC':now(),'argv':argv,'binding':binding_pin})
        event(phase,'started');phase_started=time.monotonic()
        # This process and every subprocess are inside Root's private WindowsJob.
        child=subprocess.Popen(argv,cwd=ROOT,env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1'),
                               stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        while child.poll() is None:
            boundary();time.sleep(.1)
        receipt={'phase':phase,'exit_code':child.returncode,'elapsed_seconds':time.monotonic()-phase_started,
                 'ended_UTC':now(),'child_pid':child.pid,'private_Job_descendant':True}
        result['phases'].append(receipt);save(HERE/(phase+'-receipt-v1.json'),receipt)
        event(phase,'closed',exit_code=child.returncode,elapsed_seconds=receipt['elapsed_seconds'],child_pid=child.pid)
        require(child.returncode==0,'phase_failed_'+phase)
    try:
        event('wait_existing_evaluation','started',parent=binding['existing_parent_identity'])
        prior=None;absent_since=None
        while True:
            boundary();parent=parent_state(binding['existing_parent_identity'])
            if report_path.exists():
                current=pin(report_path)
                if current==prior and (parent is None or parent['active'] is False):
                    if parent is not None:require(parent['exit_code']==0,'existing_parent_exit')
                    break
                prior=current
            if parent is None or parent['active'] is False:
                if absent_since is None:absent_since=time.monotonic()
                require(report_path.exists() or time.monotonic()-absent_since<5,'parent_closed_without_report')
            time.sleep(.5)
        report=checked(current);verify_closed(report,binding);save(HERE/'consumed-evaluation-receipt-v1.json',{'report':current,'UTC':now(),'parent_closed':True})
        event('wait_existing_evaluation','closed',report=current,existing_elapsed_seconds=report['elapsed_wall_seconds'])
        command('prepare_original_GT',[sys.executable,str(ROOT/PREPARE),'--report',str(report_path),'--report-sha256',current['sha256'],'--Root-approved-scorer-sha256',SCORER_SHA])
        overlay=pin(EVAL/'CPU-score-source-freeze-v1.json')
        command('score_original_GT',[sys.executable,str(ROOT/OWNED),'--execute','--report',str(report_path),'--freeze-sha256',overlay['sha256']])
        completion=checked(pin(EVAL/'owned-CPU-score-completion-v1.json'));score_ref=pin(EVAL/'Root-score-v1.json');score=checked(score_ref);verify_score(completion,score,current)
        save(HERE/'qualified-score-transition-v1.json',{'score':score_ref,'completion':pin(EVAL/'owned-CPU-score-completion-v1.json'),'UTC':now()})
        command('next_error_analysis_preparation',[sys.executable,str(ROOT/NEXT),'--execute','--binding',str(Path(binding_path).resolve()),'--binding-sha256',digest,'--score',score_ref['path'],'--score-sha256',score_ref['sha256']])
        next_ref=pin(HERE/'next-preparation-completion-v1.json');next_result=checked(next_ref)
        require(next_result['state']=='complete_actual_error_analysis_and_bounded_next_preparation' and next_result['new_optimizer_updates']==0,'next_preparation_actual_closed')
        source_check(binding);result.update(state='complete_existing_eval_scored_and_next_preparation_started_and_closed',
            consumed_report=current,score=score_ref,next_preparation=next_ref,source_post_verified=True,
            implemented_cycle=['existing_eval_closed','sameGT_owned_score','saved_output_error_analysis','one_bounded_next_preparation','adopt_or_retain_record'],
            not_implemented_cycle=['automatic_scientific_recipe_approval','generated_code_validation_and_OS_isolation','new_recipe_training_or_inference','next_sameeval_and_product_adoption'])
    except BaseException as error:
        result.update(error_type=type(error).__name__,error=str(error)[:400]);event('transition','failed',error_type=type(error).__name__)
    finally:
        result.update(ended_UTC=now(),elapsed_seconds=time.monotonic()-started)
        save(HERE/'transition-result-v1.json',result)
    return 0 if result['state']=='complete_existing_eval_scored_and_next_preparation_started_and_closed' else 1
