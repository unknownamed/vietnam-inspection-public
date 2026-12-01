"""Exact D10 close -> once owned CPU2/8GiB originalGT; no ML/SSH operations.
The callable port binds only genuine postprepare/postclose three pins to a Root
reviewed static graph containing the already actual model-execution freeze.
"""
from pathlib import Path
import argparse,datetime,hashlib,json,os,subprocess,sys,time,uuid
ROOT=Path(__file__).resolve().parents[3];QA=Path(__file__).resolve().parent
EVAL=ROOT/'qa-output/thread7b-native-context-head-evaluation-v1/query'
LOCAL=ROOT/'runtime/thread7b-native-context-head-evaluation-v1/query'
SUCCESS='complete_Thread_native47_context_native32_predictions_and_bounded_types_unscored'
PURPOSE='Thread_native47_context_head_original7B_native9_then_prediction_context25_type_v1'
TERMINAL='complete_prepare_execute_native47_Thread32_source_cleanup_closed_originalGT_pending'
def need(v,k):
 if v is not True:raise ValueError('D10_waiter_'+k)
def pin(path,empty=False):
 p=Path(path).resolve();s=p.lstat();need(p.is_file() and not p.is_symlink() and (0 if empty else 1)<=s.st_size<=16*1024**2,'bounded_metadata');raw=p.read_bytes();a=p.lstat();need((s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns),'stable_metadata');return {'path':str(p),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
def checked(r):
 need(type(r)is dict and set(r)=={'path','sha256','bytes'} and pin(r['path'])==r,'exact_three_pin');return json.loads(Path(r['path']).read_bytes(),parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfiniteJSON')))
def save(name,d):
 p=QA/name
 with p.open('x',encoding='utf8') as f:json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
 return pin(p)
def run_from_closed_parent(*,model_freeze,prepared,terminal,static_score_authorization,stop):
 """Return genuine owned completion three-pin or raise; never retry ML or score."""
 need(callable(stop),'callable_parent_STOP');stop()
 static=checked(static_score_authorization);need(static['review_state']=='Root_reviewed_frozen' and static['native47_postclose_ownedGT_reviewed'] is True and static['model_execution_freeze']==model_freeze,'actual_model_freeze_preapproved')
 execution=checked(model_freeze);p=checked(prepared);t=checked(terminal)
 need(execution['review_state']=='Root_reviewed_frozen' and Path(prepared['path']).resolve()==LOCAL/'prepared.json' and p['state']=='prepared_no_compute' and p['profile']['purpose']==PURPOSE and p['freeze']=={k:model_freeze[k] for k in ('path','sha256')},'genuine_actual_prepared')
 need(Path(terminal['path']).resolve()==Path(static['terminal_path']).resolve() and t['Root_freeze']==model_freeze and t['state']==static['terminal_success_state']==TERMINAL,'exact_closed_terminal')
 need(static.get('prepared') in (None,prepared) and static.get('job_id') in (None,p['job_id']),'no_rebinding_actual_prepared')
 refs={str(Path(r['path']).resolve()):r for r in static['source_pins']}
 for r in execution['source_pins']:need(refs.get(str(Path(r['path']).resolve()))==r,'preapproved_model_source_graph')
 for r in refs.values():checked_bytes=pin(r['path']);need(checked_bytes==r,'static_frozen_source_unchanged')
 bound=dict(static,prepared=prepared,job_id=p['job_id'],Root_static_authorization=static_score_authorization,actual_terminal=terminal)
 boundref=save('Root-bound-score-freeze-v1.json',bound);stop();record,continuation=run(boundref,external_stop=stop)
 need(record['state']=='complete_native47_natural_close_to_owned_original27GT_score','owned_score_failed_no_retry')
 return record['owned_score_completion']
def run(fr,external_stop=None):
 f=checked(fr);need(f['review_state']=='Root_reviewed_frozen' and f['native47_postclose_ownedGT_reviewed'] is True,'Root_reviewed_contract')
 refs={str(Path(x['path']).resolve()):x for x in f['source_pins']}
 def check():
  for path,r in refs.items():need(pin(path)==r,'frozen_source_changed')
 def stop():
  need(not (QA/'STOP').exists(),'our_explicit_STOP_no_ML_signal')
  if external_stop is not None:external_stop()
 check();stop()
 for path in (Path(__file__),QA/'score-postclose-originalGT-v1.py',QA/'run-owned-GT-score-v1.py',QA/'metric-contract-v1.json'):need(str(path.resolve()) in refs,'all_scoring_sources_frozen')
 execution=checked(f['model_execution_freeze']);prepared=checked(f['prepared']);job=prepared['job_id']
 need(execution['review_state']=='Root_reviewed_frozen' and prepared['state']=='prepared_no_compute' and prepared['profile']['purpose']==PURPOSE and prepared['freeze']=={k:f['model_execution_freeze'][k] for k in ('path','sha256')} and Path(f['prepared']['path']).resolve()==LOCAL/'prepared.json' and prepared['local_only_GT_uploaded'] is False,'genuine_exact_prepared_D10')
 need(str(uuid.UUID(job))==job and f['job_id']==job,'canonical_exact_job')
 for r in execution['source_pins']:need(refs.get(str(Path(r['path']).resolve()))==r,'same_reviewed_ML_source_graph')
 terminalpath=Path(f['terminal_path']).resolve();need(terminalpath.parent==EVAL and terminalpath.name.startswith('Root-') and terminalpath.suffix=='.json' and f['terminal_success_state']==TERMINAL,'Root_terminal_locator')
 need(not any((QA/n).exists() for n in ('waiter-once-claim-v1.json','Root-score-v1.json','closed-score-once-claim-v1.json','CPU-score-source-freeze-v1.json')),'no_duplicate_score_or_retry')
 save('waiter-once-claim-v1.json',{'Root_freeze':fr,'job_id':job,'new_model_optimizer_SSH_calls':0,'automatic_retry':False,'PID':os.getpid()})
 record={'state':'failed_D10_waiter_preserved_no_retry','Root_freeze':fr,'job_id':job,'new_model_optimizer_SSH_calls':0,'GT_score_calls':0,'automatic_ML_STOP_sent':False,'automatic_retry':False};started=time.monotonic()
 try:
  while not terminalpath.exists():stop();time.sleep(.5)
  terminalref=pin(terminalpath);time.sleep(.2);need(terminalref==pin(terminalpath),'stable_Root_terminal');terminal=checked(terminalref);record['Root_terminal']=terminalref
  if f.get('actual_terminal') is not None:need(terminalref==f['actual_terminal'],'bound_terminal_unchanged')
  need(terminal['Root_freeze']==f['model_execution_freeze'] and terminal['state']==f['terminal_success_state'] and len(terminal['steps'])==2 and [s['phase'] for s in terminal['steps']]==['prepare','execute'] and all(s['exit_code']==0 for s in terminal['steps']),'genuine_Root_natural_success')
  reportref=pin(EVAL/(job+'.json'));need(reportref==terminal['steps'][-1]['result']['receipt'],'exact_report_from_Root_execute');report=checked(reportref)
  need(report['job_id']==job and report['purpose']==PURPOSE and report['state']==SUCCESS and report['exit_code']==0 and report['cleanup_verified'] is report['source_post_verified'] is report['ssh_connection_closed'] is True and len(report['audits'])==2 and len(report['closed_maps'])==288,'closed_D10_before_GT')
  for x in report['audits']:need(x['unit_inactive'] is x['proc_scan_complete'] is x['source_pins_unchanged'] is True and x['cgroup_members'] in (None,[]) and x['owned_cwd_processes']==[] and x['receipt']['worker_cleanup_verified'] is x['receipt']['training_runtime_postexit_verified'] is True and x['receipt']['remaining_owned_gpu_processes']==0,'two_empty_runtime_cleanup_audits')
  overlayrefs=dict(refs)
  for r in (fr,f['model_execution_freeze'],f['prepared'],reportref,report['closed_worker_result'],report['closed_prediction_result'],terminalref):need(pin(r['path'])==r,'actual_postclose_metadata');overlayrefs[str(Path(r['path']).resolve())]=r
  overlay=save('CPU-score-source-freeze-v1.json',{'schema_version':1,'review_state':'Root_reviewed_frozen','purpose':'Thread_native47_originalGT_postclose_score_overlay_v1','Root_static_authorization':fr,'closed_report':reportref,'model_execution_freeze':f['model_execution_freeze'],'source_pins':list(overlayrefs.values()),'new_model_optimizer_SSH_calls':0})
  check();stop();record['GT_score_launch_attempts']=1
  need(Path(sys.executable).resolve()==(ROOT/'.venv/Scripts/python.exe').resolve(),'base_venv_pydantic_paramiko_runtime_required')
  with (QA/'owned-score-stdout.json').open('xb') as out:
   child=subprocess.Popen([sys.executable,'-B','-X','utf8',str(QA/'run-owned-GT-score-v1.py'),'--execute','--report',reportref['path'],'--freeze-sha256',overlay['sha256']],cwd=ROOT,stdout=out,stderr=subprocess.DEVNULL)
   stop_error=None
   while child.poll() is None:
    try:stop()
    except Exception as error:
     stop_error=error
     if not (QA/'STOP').exists():
      with (QA/'STOP').open('x',encoding='utf8') as marker:marker.write('D10 owned score STOP from parent guard\n')
    time.sleep(.1)
   if stop_error is not None:raise stop_error
  record['owned_score_child_exit']=child.returncode;record['owned_score_stdout']=pin(QA/'owned-score-stdout.json',empty=True);need(child.returncode==0,'owned_score_failed_no_retry')
  cr=pin(QA/'owned-CPU-score-completion-v1.json');completion=checked(cr);sr=pin(QA/'Root-score-v1.json');score=checked(sr)
  need(completion['exit_code']==0 and completion['cleanup_verified'] is completion['source_post_verified'] is True and completion['cleanup']=={'cleanup_verified':True,'remaining_processes':0} and completion['score']==sr,'actual_CPU2_Job0_sourcepost_score')
  need(score['state']=='qualified_Thread_native47_actual_prediction_only_end_to_end_originalGT_scored','actual_original27GT_score')
  check();record.update(state='complete_native47_natural_close_to_owned_original27GT_score',GT_score_calls=1,score=sr,owned_score_completion=cr,source_post_verified=True,owned_CPU_cleanup_verified=True,remote_cleanup_verified=True,image_counts=score['image_counts'],native200=score['location']['native200'],supported_type_e2e_macroF1=score['supported_type_e2e']['macro_F1'],null_reasons=score['supported_type_e2e']['null_reasons'],limited_scientific_gate_pass=score['paired_native_context_comparison']['limited_scientific_gate_pass'],automatic_product_policy_mutation=False,full_development_cycle_claimed=False)
 except Exception as error:
  record['error_type']=type(error).__name__
  if isinstance(error,ValueError) and str(error).startswith('D10_waiter_'):record['error_code']=str(error)
 finally:
  record['elapsed_seconds']=time.monotonic()-started;ref=save('closed-D10-score-continuation-v1.json',record)
 return record,ref
def main():
 p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');p.add_argument('--freeze',required=True);p.add_argument('--freeze-sha256',required=True)
 for n in ('model-freeze','prepared','terminal'):p.add_argument('--'+n);p.add_argument('--'+n+'-sha256')
 a=p.parse_args();need(a.execute,'Root_execute_required');fr=pin(a.freeze);need(fr['sha256']==a.freeze_sha256,'Root_actual_freeze')
 if a.model_freeze or a.prepared or a.terminal:
  actual={}
  for n in ('model_freeze','prepared','terminal'):
   need(bool(getattr(a,n)) and bool(getattr(a,n+'_sha256')),'all_three_actual_bindings_required');actual[n]=pin(getattr(a,n));need(actual[n]['sha256']==getattr(a,n+'_sha256'),'CLI_actual_SHA')
  completion=run_from_closed_parent(**actual,static_score_authorization=fr,stop=lambda:need(not (QA/'STOP').exists(),'our_STOP'));print(json.dumps({'state':'complete_D10_closed_parent_to_owned_original27GT_score','owned_score_completion':completion}));return 0
 record,ref=run(fr);print(json.dumps({'state':record['state'],'continuation':ref,'new_ML_or_SSH':0,'GT_score_calls':record['GT_score_calls']}));return 0 if record['state']=='complete_native47_natural_close_to_owned_original27GT_score' else 1
if __name__=='__main__':raise SystemExit(main())
