"""One fixed native-context closed200→CAL576→Thread32 query→sameGT; no retry/code editing."""
from pathlib import Path
from types import ModuleType
from threading import Event,Thread,Lock
import argparse,hashlib,json,msvcrt,os,sys,time
ROOT=Path(__file__).resolve().parents[2];QA=Path(__file__).resolve().parent;CAL=QA/'cal';QUERY=QA/'query';SCORE=QA/'score'
LOCAL=ROOT/'runtime/thread7b-native-context-head-evaluation-v1'
COMMON=ROOT/'qa-output/reviewed-development-common-claims-v1'
ACTIVE=None;ACTIVE_LOCK=Lock()
def need(v,c):
 if v is not True:raise ValueError('native_context_finite_'+c)
def pin(p):
 p=Path(p).resolve();s=p.lstat();need(p.is_file()and not p.is_symlink()and 0<s.st_size<16*1024**2,'bounded_artifact');b=p.read_bytes();a=p.lstat();need((s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns),'stable_artifact');return {'path':str(p),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
def checked(r):need(pin(r['path'])==r,'exact3pin');return json.loads(Path(r['path']).read_bytes())
def save(n,d):
 p=QA/n
 with p.open('x',encoding='utf8')as f:json.dump(d,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
 return pin(p)
def source_check(f):
 need(f['review_state']=='Root_reviewed_frozen'and f['native_context_CAL_query_sameGT_once_reviewed']is True,'Root_fixed_scope')
 refs={str((ROOT/r['path']).resolve()):dict(r,path=str((ROOT/r['path']).resolve()))for r in f['source_pins']};need(len(refs)==len(f['source_pins']),'unique_static_graph')
 for p,r in refs.items():need(pin(p)==r,'static_source_changed')
 for p in(Path(__file__),CAL/'binding_v1.py',CAL/'qualify-closed-head-v1.py',CAL/'cal-worker-v1.py',CAL/'cal-guard-v1.py',CAL/'run-owned-CAL576-v1.py',QUERY/'run-from-closed-CAL-once-v1.py'):
  need(str(p.resolve())in refs,'fixed_only_executors_frozen')
 return refs
def module(p,refs,name):
 p=p.resolve();need(pin(p)==refs[str(p)],'module_pinned_before_import');m=ModuleType(name);m.__file__=str(p);sys.modules[name]=m;exec(compile(p.read_bytes(),str(p),'exec'),m.__dict__);return m
def set_active(phase):
 global ACTIVE
 with ACTIVE_LOCK:ACTIVE=phase
def signal_active():
 # This trial's active stage only. No historical or independent work signals.
 with ACTIVE_LOCK:
  dirs=(CAL,LOCAL/'cal')if ACTIVE=='cal'else(QUERY,LOCAL/'query')if ACTIVE=='query'else()
  for d in dirs:
   if d.exists():
    try:
     with(d/'STOP').open('x',encoding='utf8')as f:f.write('native-context single-owner STOP; this active stage only\n')
    except FileExistsError:pass
def stop():
 if(QA/'STOP').exists():signal_active();raise ValueError('native_context_finite_owned_STOP')
def run(fr):
 f=checked(fr);refs=source_check(f);need(os.name=='nt'and Path(sys.executable).resolve()==ROOT/'.venv/Scripts/python.exe','existing_Windows_basevenv')
 need(not(QA/'loop-once-claim-v1.json').exists()and not(QA/'STOP').exists(),'one_trial_no_retry')
 COMMON.mkdir(parents=True,exist_ok=True);lock=(COMMON/'project-owner.lock').open('a+b');locked=False;record={'state':'failed_native_context_evaluation_preserved_no_retry','Root_static_authorization':fr,'automatic_retry':False,'new_training_calls':0,'new_code_generation':0,'automatic_product_or_best_replacement':False,'steps':[]};began=time.monotonic();done=Event();watch=None
 try:
  lock.seek(0,2)
  if lock.tell()==0:lock.write(b'0');lock.flush();os.fsync(lock.fileno())
  lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1);locked=True
  save('loop-once-claim-v1.json',{'Root_static_authorization':fr,'PID':os.getpid(),'finite_stages':['closed_head_binding','CAL576','Thread32_query_and_ownedGT'],'project_owner_lock':str(COMMON/'project-owner.lock'),'lock_scope':'participating reviewed adapters only; existing guards remain authority','automatic_retry':False})
  def monitor():
   while not done.wait(.1):
    if(QA/'STOP').exists():signal_active()
  watch=Thread(target=monitor,name='native-context-own-STOP-only',daemon=True);watch.start()
  q=module(CAL/'qualify-closed-head-v1.py',refs,'_native_context_closed_head_data');b,br,metadata=q.qualify();record['closed_head_binding']=br;stop()
  dynamic=dict(refs)
  for r in[fr,br,*metadata]:
   need(pin(r['path'])==r,'actual_closed_metadata');dynamic[str(Path(r['path']).resolve())]=r
  # CP SHA is accepted only from the genuinely closed, fixed native200 result.
  cp=b['checkpoint'];need(set(cp)=={'path','sha256','bytes'}and Path(cp['path']).resolve()==ROOT/'runtime/thread7b-native-TRAIN-context-CPU200-v1/patch-head200.pt','only_fixed_actual_final200_CP');dynamic[str(Path(cp['path']).resolve())]=cp
  cf=save('cal-execution-freeze-v1.json',{'schema_version':1,'review_state':'Root_reviewed_frozen','purpose':'one_native_context_closed200_originalCAL576_data_binding','Root_static_authorization':fr,'actual_head_binding':br,'source_pins':list(dynamic.values()),'new_backbone_optimizer_training_calls':0,'data_binding_only_no_code_changes':True})
  parent=module(CAL/'run-owned-CAL576-v1.py',refs,'_native_context_CAL_owned_parent');parent.configure_head_binding(br['path']);set_active('cal')
  for phase,fn in(('prepare',parent.prepare),('execute',parent.execute)):
   source_check(f);stop();value=fn(cf['path']);record['steps'].append({'phase':'CAL_'+phase,'result':value})
   need(value['state']==('prepared_no_compute'if phase=='prepare'else'complete_CAL576_calibrated_closed'),'actual_CAL_phase_success_no_retry')
  cr=value['calibration_binding'];cal=checked(cr);report=checked(value['receipt'])
  need(cal['state']=='complete_closed_original_CAL64_MAX_strict_cut_for_native_context_head200'and cal['original_CPU_head_binding']==b['original_CPU_head_binding']and cal['checkpoint']==cp and cal['head_state_SHA']==b['head_state_SHA']and cal['fixed_statistics_SHA']==b['fixed_statistics_SHA']and cal['source_freeze']==cf and cal['official_head_calls']==576 and cal['normal_photo_count']==64 and cal['Torch_threads']==4 and cal['profile_reference_head_calls']==0 and report['cleanup_verified']is report['source_post_verified']is report['ssh_connection_closed']is True and len(report['audits'])==2 and all(a['receipt']['training_runtime_postexit_verified']is True for a in report['audits']),'genuine_closed_CAL_data_before_query')
  record['calibration_binding']=cr;set_active(None);source_check(f);stop()
  callback=module(QUERY/'run-from-closed-CAL-once-v1.py',refs,'_native_context_fixed_query_score');set_active('query')
  closed=callback.run_from_closed_CAL(head_binding=b['original_CPU_head_binding'],cal_binding=cr,static_authorization=fr,stop=stop)
  completion=checked(closed);need(completion['cleanup_verified']is completion['source_post_verified']is True and completion['cleanup']=={'cleanup_verified':True,'remaining_processes':0}and completion['exit_code']==0,'owned_CPU2_sameGT_closed')
  record.update(state='complete_native_context_CAL576_query32_ownedGT_once',owned_GT_completion=closed,calibration_binding=cr,source_post_verified=True,automatic_product_or_best_replacement=False);set_active(None);source_check(f)
 except BaseException as error:
  # Parent execute paths own their lease/2-audit cleanup. Never dispatch another stage after failure.
  record.update(error_type=type(error).__name__,error_code=str(error)[:240]if isinstance(error,ValueError)else None)
 finally:
  done.set()
  if watch is not None:watch.join()
  record['elapsed_seconds']=time.monotonic()-began
  try:source_check(f);record['source_post_verified']=True
  except Exception as error:record.update(source_post_verified=False,source_post_error_type=type(error).__name__)
  ref=save('loop-completion-v1.json'if locked else'owner-lock-failure-%d.json'%time.monotonic_ns(),record)
  if locked:lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
  lock.close()
 return record,ref
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');p.add_argument('--freeze',required=True);p.add_argument('--freeze-sha256',required=True);a=p.parse_args();need(a.execute,'Root_execute_only');r=pin(a.freeze);need(r['sha256']==a.freeze_sha256,'Root_actual_SHA');d,ref=run(r);print(json.dumps({'state':d['state'],'completion':ref}));raise SystemExit(0 if d['state']=='complete_native_context_CAL576_query32_ownedGT_once'and d['source_post_verified']else 1)
