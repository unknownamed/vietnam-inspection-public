"""One reviewed D10 continuation from the actual closed T6 diagnosis.

Uses the frozen project loop/phase runner. No recipe generation, retry, agent,
model import or daemon. The selected existing lab guard remains the in-flight
resource/ownership authority; this port probes only before a new dispatch.
"""
from __future__ import annotations
import argparse,datetime,hashlib,json,os,subprocess,sys,time
from pathlib import Path
from threading import Event
from types import ModuleType
ROOT=Path(__file__).resolve().parents[2];QA=Path(__file__).resolve().parent
MODEL=ROOT/'qa-output/thread7b-D10-headchange-native32-v1'
REMOTE_LOCAL=ROOT/'runtime/thread7b-D10-headchange-native32-v1'
SCORE=ROOT/'qa-output/thread7b-D10-headchange-score-v1'
COMMON=ROOT/'qa-output/reviewed-development-common-claims-v1'
PURPOSE='actual_T6_diagnosis_to_reviewed_D10_project_common_continuation_v1'
SCOPE='Thread_D10_existing_GTweighted200_headchange_original7B_native9_then_prediction_context25_type_v1'
MODEL_COMPLETE='complete_Thread_D10_headchange_native32_predictions_and_bounded_types_unscored'
TERMINAL='complete_prepare_execute_D10_Thread32_source_cleanup_closed_originalGT_pending'
GIB=1024**3
ACTIVE={}

def need(v,c):
 if v is not True:raise ValueError('project_continuation_'+c)
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def pin(path,*,stdout_empty=False):
 p=Path(path).resolve();s=p.lstat();need(p.is_file()and not p.is_symlink()and 0<=s.st_size<=16*1024**2,'bounded_regular')
 need(s.st_size>0 or stdout_empty and p.parent==QA and p.name.endswith('-stdout.json'),'empty_only_own_stdout')
 b=p.read_bytes();a=p.lstat();need((s.st_ino,s.st_size,s.st_mtime_ns)==(a.st_ino,a.st_size,a.st_mtime_ns),'stable_pin');return {'path':str(p),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
def checked(ref):need(pin(ref['path'])==ref,'exact_pin');return json.loads(Path(ref['path']).read_bytes())
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def save(name,value):
 p=Path(name)if Path(name).is_absolute()else QA/name
 need(p.parent in(QA,MODEL),'only_owned_metadata_destination')
 with p.open('x',encoding='utf8')as f:json.dump(value,f,indent=2,ensure_ascii=False,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
 return pin(p)
def event(state,**kw):
 with (QA/'port-events.jsonl').open('a',encoding='utf8')as f:json.dump({'UTC':now(),'monotonic':time.monotonic(),'state':state,**kw},f,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
def load(ref,name):
 need(pin(ref['path'])==ref,'source_before_import');m=ModuleType(name);m.__file__=ref['path'];sys.modules[name]=m;exec(compile(Path(ref['path']).read_bytes(),ref['path'],'exec'),m.__dict__);return m

def source_check(freeze,*,ready=True):
 need(freeze['purpose']==PURPOSE and freeze['claim_root']==str(COMMON.resolve()),'exact_port_scope')
 if ready:need(freeze['review_state']=='Root_reviewed_frozen','Root_review_required')
 refs={str(Path(r['path']).resolve()):r for r in freeze['source_pins']};need(len(refs)==len(freeze['source_pins']),'unique_source_paths')
 for p,r in refs.items():need(pin(p)==r,'frozen_source_changed')
 for p in (Path(__file__),QA/'run-owned-project-continuation-v1.py',ROOT/'mnc_harness/reviewed_development_loop_v1.py',ROOT/'mnc_harness/reviewed_phase_handoff_v1.py',ROOT/'mnc_harness/process_runner.py'):
  need(str(p.resolve())in refs,'port_source_required')
 seeds=freeze['closed_T6_diagnosis'];c=checked(seeds['owned_completion']);r=checked(seeds['result']);i=checked(seeds['interpretation'])
 need(c['exit_code']==0 and c['cleanup_verified']is c['source_post_verified']is True and c['cleanup']=={'cleanup_verified':True,'remaining_processes':0} and c['diagnosis-result-v1.json']==seeds['result'] and i['result']==seeds['result'] and i['owned_CPU2_completion']==seeds['owned_completion'],'actual_closed_diagnosis_seed_not_replayed')
 task=freeze.get('next_reviewed_task')
 if not ready or task is None:return refs,task
 need(task['scope']==SCOPE and Path(task['parent']['path']).resolve()==MODEL/'run-owned-D10-v1.py' and task['parent']==refs[str(MODEL/'run-owned-D10-v1.py')],'only_actual_D10_owned_runner')
 mf=checked(task['model_freeze']);need(mf['review_state']=='Root_reviewed_frozen' and mf['execution_gpu_uuid']==task['gpu_uuid'],'actual_model_freeze_GPU')
 inventory=checked(task['model_source_inventory'])
 for key in ('source_pins','runtime_source_pins','reused_execution_dependency_pins','reused_dependency_pins'):
  for r in inventory.get(key,[]):need(refs.get(str(Path(r['path']).resolve()))==r,'reviewed_model_closure')
 for r in mf['source_pins']:need(refs.get(str(Path(r['path']).resolve()))==r,'actual_model_freeze_closure')
 auth=checked(task['static_score_authorization']);need(auth['thread_D10_postclose_ownedGT_reviewed']is True and auth['model_execution_freeze']==task['model_freeze'] and Path(auth['terminal_path']).resolve()==MODEL/'Root-prepare-execute-completion-v1.json' and auth['terminal_success_state']==TERMINAL,'exact_postclose_static_authorization')
 for r in auth['source_pins']:need(refs.get(str(Path(r['path']).resolve()))==r,'reviewed_postclose_closure')
 need(task['score_port']==refs[str(Path(task['score_port']['path']).resolve())] and Path(task['score_port']['path']).resolve().parent==SCORE,'exact_score_callable')
 need(task['local_supervisor_memory_MiB']==8192 and task['local_supervisor_CPU_cores']==2,'bounded_supervisor')
 need(task['lab_resource_authority']=='existing_parent_admission_and_exact_inflight_guard' and task['helper_agent_port']=='unused_no_dispatch','no_unbound_executor_or_agent')
 return refs,task

def signal_stop():
 # Only work actually started by this owner. Never signal current342/T6/other roots.
 for phase in tuple(ACTIVE):
  dirs=(MODEL,REMOTE_LOCAL)if phase=='model'else(SCORE,)
  for d in dirs:
   if d.exists():
    try:
     with (d/'STOP').open('x',encoding='utf8')as f:f.write('reviewed project owner STOP\n')
    except FileExistsError:pass

def remote_closed(report,*,success):
 need(report['cleanup_verified']is report['source_post_verified']is report['ssh_connection_closed']is True and len(report['audits'])==2,'remote_owner_source_cleanup_required')
 for a in report['audits']:
  receipt=a.get('receipt');need(isinstance(receipt,dict)and a['unit_inactive']is a['source_pins_unchanged']is a['proc_scan_complete']is True and a['cgroup_members']in(None,[])and a['owned_cwd_processes']==[]and receipt['worker_cleanup_verified']is True and receipt['remaining_owned_gpu_processes']==0,'two_exact_owned_empty_audits')
  if success:need(receipt['training_runtime_postexit_verified']is True,'new_runtimepostexit_required_for_scientific_success')

def admission(task,refs):
 # Two fresh original-parent snapshots, once for this new task; no resident SSH monitor.
 parent=load(task['parent'],'_D10_continuation_parent');connector_ref=refs[str(ROOT/'tools/run-lab-cuda-smoke.py')];b=load(connector_ref,'_D10_continuation_connector');parent.GPU=task['gpu_uuid'];client=None;started=time.monotonic();frames=[]
 try:
  client=b.connect()
  for n in range(2):
   sent=time.monotonic();raw=parent.protected_snapshot(b,client,frames[0]['raw']if frames else None,required_output_bytes=96*1024**2);received=time.monotonic();need(received-sent<=5,'fresh_admission_RTT')
   frames.append({'raw':raw,'received_local_monotonic':received,'RTT_seconds':received-sent,'remote_wall_used_for_local_age':False})
   if n==0:time.sleep(1)
 finally:
  if client is not None:client.close()
 ref=save('fresh-D10-admission-v1.json',{'state':'qualified_fresh_existing_parent_cold_admission_not_ML_started','frames':frames,'ssh_connection_closed':True,'elapsed_seconds':time.monotonic()-started,'prospective_private_cap_bytes':40*GIB,'host_reserve_bytes':32*GIB,'RAM_available_min_bytes':72*GIB,'current_MemAvailable_includes_existing_warm_usage':True,'warm_caps_credited_as_actual_usage':0,'inflight_authority':'original_exact_guard_and_lease','new_ML':0})
 return ref

def command(phase,parent,flag,task,stop,freeze):
 need(not stop.is_set()and not(QA/'STOP').exists(),'STOP_before_dispatch');source_check(freeze)
 outpath=QA/(phase+'-stdout.json');started=time.monotonic();code=None;result=None;ACTIVE['model']=True
 try:
  with outpath.open('xb')as out:
   p=subprocess.Popen([sys.executable,'-B','-X','utf8',parent['path'],flag,'--freeze',task['model_freeze']['path'],'--gpu-uuid',task['gpu_uuid']],cwd=ROOT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8'),stdout=out,stderr=subprocess.DEVNULL)
   while p.poll()is None:
    if stop.is_set()or(QA/'STOP').exists():stop.set();signal_stop()
    if outpath.stat().st_size>1024**2:
     stop.set();signal_stop();event('bounded_parent_stdout_exceeded_cleanup_wait',phase=phase)
    time.sleep(.1)
   code=p.returncode
  raw=outpath.read_bytes()
  if code==0 and raw:result=json.loads(raw)
 except BaseException as error:
  signal_stop();event('owned_command_exception_cleanup_unverified',phase=phase,error_type=type(error).__name__)
  raise
 finally:ACTIVE.pop('model',None)
 source_check(freeze);ref=save(phase+'-command-receipt-v1.json',{'state':'closed_command'if code==0 else'failed_command_preserved','exit_code':code,'result':result,'stdout':pin(outpath,stdout_empty=True),'elapsed_seconds':time.monotonic()-started,'automatic_retry':False})
 return code,result,ref

def model_phase(task,freeze,stop):
 steps=[];cost=[]
 code,result,costref=command('prepare',task['parent'],'--prepare',task,stop,freeze);cost.append(costref)
 if code!=0:
  prep=json.loads((REMOTE_LOCAL/'prepared.json').read_bytes())if(REMOTE_LOCAL/'prepared.json').exists()else None
  need(isinstance(prep,dict)and prep['compute_started']is False and prep['ssh_connection_closed']is True,'failed_prepare_cleanup_unverified')
  return 'validated_failed',cost,None,None
 need(result['state']=='prepared_no_compute','genuine_prepare');steps.append({'phase':'prepare','exit_code':0,'result':result});prepared=pin(REMOTE_LOCAL/'prepared.json');pdoc=checked(prepared);need(pdoc['state']=='prepared_no_compute'and pdoc['freeze']=={'path':task['model_freeze']['path'],'sha256':task['model_freeze']['sha256']},'same_prepared_model_freeze')
 code,result,costref=command('execute',task['parent'],'--execute',task,stop,freeze);cost.append(costref)
 reportpath=MODEL/(pdoc['job_id']+'.json');reportref=pin(reportpath);report=checked(reportref);success=code==0 and report['state']==MODEL_COMPLETE
 remote_closed(report,success=success)
 if not success:
  terminal=save(MODEL/'Root-prepare-execute-completion-v1.json',{'Root_freeze':task['model_freeze'],'state':'failed_D10_prepare_execute_original_failure_preserved','steps':steps+[{'phase':'execute','exit_code':code,'result':{'state':report['state'],'receipt':reportref}}],'original_parent':reportref,'cleanup_verified':True,'source_post_verified':True,'new_retry':False})
  return 'validated_failed',cost,prepared,terminal
 need(result['receipt']==reportref,'genuine_execute_receipt');steps.append({'phase':'execute','exit_code':0,'result':result})
 terminal=save(MODEL/'Root-prepare-execute-completion-v1.json',{'Root_freeze':task['model_freeze'],'state':TERMINAL,'steps':steps,'actual_prepared':prepared,'cleanup_verified':True,'source_post_verified':True,'lab_inflight_authority':'existing_guard','next_CPU_score_only':True,'full_independent_cycle_claimed':False})
 return 'complete',cost,prepared,terminal

def record_saved_score(score_ref,freeze):
 score=checked(score_ref);control=checked(freeze['closed_T6_diagnosis']['control_score']);need(len(score['per_image'])==len(control['per_image'])==32,'same_original32_saved_score')
 def key(r):return r['sample_id']
 old={key(r):r for r in control['per_image']};new={key(r):r for r in score['per_image']};need(set(old)==set(new),'same_saved_membership')
 changes=[]
 for sid in sorted(old):
  a,b=old[sid],new[sid];changes.append({'sample_id':sid,'control':a,'D10':b})
 return save('saved-D10-diagnosis-next-prerequisites-v1.json',{'state':'complete_saved_D10_comparison_no_new_matching_or_recipe','score':score_ref,'control_score':freeze['closed_T6_diagnosis']['control_score'],'image_counts':score['image_counts'],'control_image_counts':control['image_counts'],'native200':score['location']['native200'],'control_native200':control['location']['native200'],'supported_type_e2e':score['supported_type_e2e'],'saved_per_image_join':changes,'new_GT_matching':0,'new_feature_model_calls':0,'observational_not_TRAIN_cause_proof':True,'next_reviewed_task':None,'next_prerequisites':['Root scientific review of saved D10 comparison and one TRAIN-grounded cause','an actual new immutable source/input/budget/gate qualification before any further ML'],'automatic_product_replacement':False,'full_autonomous_cycle_complete':False})

def run(freeze_path,freeze_sha):
 fr=pin(freeze_path);need(fr['sha256']==freeze_sha,'Root_freeze_SHA');freeze=checked(fr);refs,task=source_check(freeze);need(task is not None,'next_D10_source_not_ready_no_ML_demo')
 sys.path.insert(0,str(ROOT));from mnc_harness.reviewed_development_loop_v1 import Resources,ReviewedWork,Prepared,ReviewedDevelopmentLoop
 ownership=load(refs[str(ROOT/'qa-output/surface7b-channel-adapter-reviewed-loop-v2/loop-port-v2.py')],'_verified_rootJob_measurement_only')
 # Only the pure native local measurement is reused; old trial/observer/run code is not called.
 ownership._OWN_ROOT_ID=None;cache={};products={};sources=tuple(refs.values());seedtuple=tuple(freeze['closed_T6_diagnosis'].values());need(all(isinstance(x,dict)and set(x)=={'path','sha256','bytes'}for x in seedtuple),'seed_exact3pins')
 def observe_unlogged(reserved):
  if cache and time.monotonic()-cache['at']<.75:return cache['value']
  available,own,facts=ownership.local_owned_measurement();safe={'local.cpu':2,'local.ram_bytes':max(0,available+own-GIB),'project.single_dispatch_lane':1}
  proof=save('resources-%d.json'%time.monotonic_ns(),{'state':'fresh_same_local_clock_exact_rootJob_lowerbound','available_RAM_bytes':available,'verified_exact_rootJob_private_commit_lowerbound_bytes':own,'excluded_nested_descendants_zero_credit':ownership._LAST_OWN_DIAGNOSTIC,'own_numeric_processes':facts,'safe_total':safe,'local_reserve_bytes':GIB,'reserved':reserved,'lab_RAM_or_GPU_cap_not_credited_as_usage':True,'lab_inflight_protection_authority':'existing_owned_guard; this local sample is not a remote resourceframe','lab_new_dispatch_requires_separate_fresh_parent_admission':True})
  value=Resources(time.monotonic(),safe,True,True,proof);cache.update(at=time.monotonic(),value=value);return value
 def observe(reserved):
  try:return observe_unlogged(reserved)
  except Exception as error:
   event('local_resource_protection_unqualified',error_type=type(error).__name__,error_code=str(error)[:180],numeric_own_diagnostic=getattr(ownership,'_LAST_OWN_DIAGNOSTIC',None))
   raise
 stages=('evaluate','score','diagnose')
 def terminal(stage,outcome,underlying,**extra):return save(stage+'-qualified-terminal-v1.json',dict(state='qualified_project_owned_terminal',stage=stage,outcome=outcome,cleanup_verified=True,source_post_verified=True,underlying_receipts=underlying,**extra))
 def execute(stage,stop):
  source_check(freeze)
  if stage=='evaluate':
   outcome,cost,prepared,tref=model_phase(task,freeze,stop);products.update(prepared=prepared,terminal=tref);return terminal(stage,outcome,cost,Root_terminal=tref,actual_prepared=prepared)
  if stage=='score':
   ACTIVE['score']=True
   try:
    port=load(task['score_port'],'_D10_exact_postclose_callable')
    def check_stop():
     if stop.is_set()or(QA/'STOP').exists():signal_stop();raise ValueError('project_STOP')
     return False
    try:completion_ref=port.run_from_closed_parent(model_freeze=task['model_freeze'],prepared=products['prepared'],terminal=products['terminal'],static_score_authorization=task['static_score_authorization'],stop=check_stop)
    except Exception as error:
     event('score_callback_exception_preserved',error_type=type(error).__name__)
     completion_ref=pin(SCORE/'owned-CPU-score-completion-v1.json')
     c=checked(completion_ref);need(c.get('exit_code')!=0,'callback_failed_after_success_requires_reconciliation')
   finally:ACTIVE.pop('score',None)
   c=checked(completion_ref);need(c['cleanup_verified']is c['source_post_verified']is True and c['cleanup']=={'cleanup_verified':True,'remaining_processes':0},'CPU2_cleanup')
   if c['exit_code']!=0:return terminal(stage,'validated_failed',[completion_ref])
   products['score']=c['score'];checked(products['score']);return terminal(stage,'complete',[completion_ref],score=products['score'])
  diagnosis=record_saved_score(products['score'],freeze);return terminal(stage,'complete',[diagnosis],next_work_ready=False)
 def prepare(completed):
  closed=[checked(r)for r in completed.values()]
  if any(r['outcome']=='validated_failed'for r in closed):return Prepared(blockers=('closed failure preserved; no retry or next ML',),finished=True)
  if len(closed)==3:return Prepared(blockers=('further new scientifically reviewed work is not yet prepared',),finished=True)
  stage=stages[len(closed)]
  if stage=='evaluate':
   absent=[MODEL/'prepare-once-claim-v1.json',MODEL/'execute-once-claim-v1.json',REMOTE_LOCAL/'prepared.json']
   if any(p.exists()for p in absent):return Prepared(blockers=('existing D10 owner/claim/prepared output requires reconciliation; never replay',),finished=True)
   try:products['admission']=admission(task,refs)
   except Exception as error:event('new_autostart_blocked_resource_unqualified',error_type=type(error).__name__);return Prepared(blockers=('fresh exact D10 parent admission unavailable; active external work untouched',),finished=True)
  identity=digest({'scope':SCOPE,'stage':stage,'semantic_identity':task['semantic_identity'],'original_seed_result_SHA':freeze['closed_T6_diagnosis']['result']['sha256']})
  inputs=seedtuple+tuple(completed.values());demand={'local.cpu':2,'local.ram_bytes':8*GIB,'project.single_dispatch_lane':1};expected={'state':'qualified_project_owned_terminal','stage':stage,'cleanup_verified':True,'source_post_verified':True}
  qual=save(stage+'-review-derived-qualification-v1.json',{'work_identity':identity,'validation_passed':True,'data_roles_verified':True,'source_pins':list(sources),'input_pins':list(inputs),'demand':demand,'expected_receipt':expected,'execution_boundary':'existing_owned_runner_or_verified_OS_isolation','Root_static_authorization':fr,'scope':'only actual reviewed D10 existing runner + genuine closed receipts; not a new recipe approval'})
  def ready():
   source_check(freeze)
   if stage=='evaluate'and any(p.exists()for p in (MODEL/'prepare-once-claim-v1.json',MODEL/'execute-once-claim-v1.json',REMOTE_LOCAL/'prepared.json')):raise ValueError('existing_runner_claim_or_prepared_no_retry')
   sample=observe({});need(all(sample.safe_total.get(k,0)>=v for k,v in demand.items()),'fresh_local_capacity_before_new_dispatch')
   return True,'Root reviewed existing finite owned runner'
  work=ReviewedWork(stage,'supported_type',stage,identity,(),demand,sources,inputs,qual,expected,ready,lambda stop:execute(stage,stop))
  return Prepared((work,))
 loop=ReviewedDevelopmentLoop(QA/'loop',prepare=prepare,observe=observe,revision=lambda:fr['sha256'],port_source_pins=sources,claim_root=COMMON,side_conversation=True,poll_seconds=.75)
 result=loop.run(max_batches=4,idle_seconds=0);source_check(freeze);result.update(Root_freeze=fr,seed_replayed=False,actual_new_ML_complete=bool(products.get('score')),automatic_policy_replacement=False,full_independent_development_cycle_claimed=False,helper_agent_calls=0,lab_inflight_resource_port='existing_guard_not_fake_local_frame',loop_completion_is_not_gate_pass=True)
 save('continuation-result-v1.json',result);return 0 if result['cleanup_verified']and bool(products.get('score'))else 1

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--freeze',required=True);p.add_argument('--freeze-sha256',required=True);p.add_argument('--execute',action='store_true');a=p.parse_args();need(a.execute,'owned_entry_only');raise SystemExit(run(a.freeze,a.freeze_sha256))
