"""One exact active tail receipt -> reviewed preparation -> owned original GT score.

This observes the existing parent; it cannot restart or stop that computation.
No scheduler, retry, new model inference, candidate execution or training.
"""
from pathlib import Path
import argparse,datetime,hashlib,json,subprocess,sys,time,uuid
ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'qa-output/surface7b-residual32-GTweight-aggregate-v1'
TAIL=ROOT/'qa-output/surface7b-residual32-GTweight-missing-tail-v1'
LOCAL=ROOT/'runtime/surface7b-residual32-GTweight-missing-tail-v1'
FREEZE=QA/'Root-chain-source-freeze-v1.json'


def pin(path):
    p=Path(path);p=p if p.is_absolute() else ROOT/p;p=p.resolve();a=p.stat();raw=p.read_bytes();z=p.stat()
    if p.is_symlink() or len(raw)>24*1024**2 or (a.st_ino,a.st_size,a.st_mtime_ns)!=(z.st_ino,z.st_size,z.st_mtime_ns):raise ValueError('stable_bounded_chain_file')
    return {'path':str(p),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}


def doc(path):return json.loads(Path(path).read_bytes())
def save(name,value):
    with (QA/name).open('x',encoding='utf-8') as f:json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)


def main():
    p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');p.add_argument('--freeze-sha256');a=p.parse_args()
    if not a.execute:return 0
    if pin(FREEZE)['sha256']!=a.freeze_sha256:raise ValueError('Root_chain_freeze_SHA')
    freeze=doc(FREEZE)
    if freeze['review_state']!='Root_reviewed_frozen' or freeze['purpose']!='GTweight_tail769_natural_close_then_owned_GT_once_v1':raise ValueError('Root_one_fixed_chain')
    def check():
        names=set()
        for ref in freeze['source_pins']:
            actual=pin(ref['path'])
            if any(actual[k]!=ref[k] for k in ('sha256','bytes')):raise ValueError('chain_source_changed')
            names.add(actual['path'])
        for name in (Path(__file__),ROOT/'tools/prepare-surface7b-GTweight-tail-aggregate-score-v1.py',ROOT/'tools/run-owned-surface7b-GTweight-aggregate-GT-score-v1.py',ROOT/'tools/score-surface7b-GTweight-failed-plus-tail-v1.py',ROOT/'tools/score-surface7b-GTweight-aggregate-child-v1.py',ROOT/'mnc_harness/surface7b_GTweight_tail_aggregate_binding_v1.py'):
            if str(name.resolve()) not in names:raise ValueError('required_chain_source')
    check();job=freeze['tail_job_id'];assert str(uuid.UUID(job))==job
    prepared=doc(LOCAL/'prepared.json')
    if prepared['job_id']!=job or prepared['freeze']['sha256']!=freeze['tail_freeze_sha256'] or pin(LOCAL/'prepared.json')['sha256']!=freeze['prepared_sha256']:raise ValueError('exact_existing_tail_locator')
    if pin(ROOT/'tools/score-surface7b-GTweight-failed-plus-tail-v1.py')['sha256']!=freeze['approved_scorer_sha256']:raise ValueError('Root_fixed_scorer')
    def stopped():return (QA/'STOP').exists() or (TAIL/'STOP').exists() or (LOCAL/'STOP').exists()
    if stopped():raise ValueError('STOP_before_chain')
    save('wait-score-once-claim-v1.json',{'freeze':pin(FREEZE),'tail_job_id':job,'new_ML':0,'parent_control':False,'UTC':datetime.datetime.now(datetime.timezone.utc).isoformat()})
    started=time.monotonic();result={'state':'failed_chain_preserved_no_retry','tail_job_id':job,'source_freeze':pin(FREEZE),'commands':[],'new_model_optimizer_or_SSH_operations':0,'observed_parent_restarted':False}
    try:
        report=TAIL/(job+'.json')
        while True:
            if stopped():raise ValueError('STOP_waiting_exact_tail')
            if report.exists():
                try:
                    rp=pin(report);closed=doc(report);time.sleep(.1)
                    if pin(report)==rp:break
                except (ValueError,json.JSONDecodeError):pass
            time.sleep(.25)
        result['naturally_closed_report']=rp
        if not (closed['job_id']==job and closed['freeze']['sha256']==freeze['tail_freeze_sha256'] and closed['state']=='complete_missing_tail_unscored'
                and closed['exit_code']==0 and all(closed[k] is True for k in ('cleanup_verified','source_post_verified','ssh_connection_closed'))
                and len(closed['audits'])==2 and len(closed['closed_maps'])==len(closed['closed_metadata'])==769):raise ValueError('failed_or_partial_tail_no_GT_dispatch')
        check()
        def command(phase,argv):
            if stopped():raise ValueError('STOP_before_'+phase)
            start=time.monotonic();done=subprocess.run(argv,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
            result['commands'].append({'phase':phase,'exit_code':done.returncode,'elapsed_seconds':time.monotonic()-start,'stdout_bytes':len(done.stdout),'stderr_bytes':len(done.stderr)})
            if done.returncode!=0:raise ValueError(phase+'_failed_no_retry')
        command('prepare_closed95plus769',[sys.executable,'-X','utf8',str(ROOT/'tools/prepare-surface7b-GTweight-tail-aggregate-score-v1.py'),'--tail-report',str(report),'--tail-report-sha256',rp['sha256'],'--Root-approved-scorer-sha256',freeze['approved_scorer_sha256'],'--chain-freeze-sha256',a.freeze_sha256])
        overlay=pin(QA/'CPU-score-source-freeze-v1.json')
        command('owned_original_GT_score',[sys.executable,'-X','utf8',str(ROOT/'tools/run-owned-surface7b-GTweight-aggregate-GT-score-v1.py'),'--freeze-sha256',overlay['sha256']])
        completion=doc(QA/'owned-CPU-score-GTW-completion-v1.json')
        if not (completion['exit_code']==0 and completion['cleanup_verified'] is completion['source_post_verified'] is True and completion['cleanup']=={'cleanup_verified':True,'remaining_processes':0} and set(completion['scores'])=={'GTW'}):raise ValueError('owned_GT_closure_required')
        scorepin=pin(QA/'Root-GTW-score-v1.json');score=doc(scorepin['path']);check()
        result.update(state='complete_existing_tail_to_owned_sameGT_score_once',score=scorepin,owned_completion=pin(QA/'owned-CPU-score-GTW-completion-v1.json'),image_counts=score['image_counts'],native_location=score['location']['native200'],gate=score['trial_experiment_adopt_gate_met'],no_optimizer_extension=True)
    except BaseException as error:result.update(error_type=type(error).__name__,error_code=str(error)[:200])
    finally:
        try:check();result['source_post_verified']=True
        except Exception:result['source_post_verified']=False
        result['elapsed_seconds']=time.monotonic()-started;save('wait-score-result-v1.json',result)
    print(json.dumps({'state':result['state'],'receipt':pin(QA/'wait-score-result-v1.json'),'image_counts':result.get('image_counts'),'gate':result.get('gate')}))
    return 0 if result['state']=='complete_existing_tail_to_owned_sameGT_score_once' and result['source_post_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
