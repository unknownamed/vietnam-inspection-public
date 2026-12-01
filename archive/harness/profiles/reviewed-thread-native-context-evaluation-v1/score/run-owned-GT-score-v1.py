"""One owned CPU2/8GiB original-GT score; inert until explicit Root --execute."""
from pathlib import Path
from types import ModuleType
import argparse,datetime,hashlib,json,os,sys,time
ROOT=Path(__file__).resolve().parents[3];HERE=ROOT/'qa-output/thread7b-native-context-head-evaluation-v1/score'
FREEZE=HERE/'CPU-score-source-freeze-v1.json';OUTPUT=HERE/'Root-score-v1.json'
def require(v,c):
 if v is not True:raise ValueError('ThreadD10_owned_GT_'+c)
def pin(path):
 p=Path(path);raw=p.read_bytes();return {'path':str(p.resolve()),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
def save(name,value):
 with (HERE/name).open('x',encoding='utf8') as f:json.dump(value,f,indent=2);f.write('\n')
def main():
 p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');p.add_argument('--report');p.add_argument('--freeze-sha256');a=p.parse_args()
 if not a.execute:print(json.dumps({'state':'inert_source_only','new_execution':False}));return
 require(Path(sys.executable).resolve()==(ROOT/'.venv/Scripts/python.exe').resolve(),'exact_base_venv_runtime')
 require(bool(a.report) and bool(a.freeze_sha256),'Root_closed_report_and_exact_reviewed_overlay_required')
 reportpath=Path(a.report).resolve();raw=FREEZE.read_bytes();require(hashlib.sha256(raw).hexdigest()==a.freeze_sha256,'Root_exact_overlay');freeze=json.loads(raw)
 require(freeze['review_state']=='Root_reviewed_frozen' and freeze['purpose']=='Thread_native47_originalGT_postclose_score_overlay_v1' and pin(reportpath)==freeze['closed_report'],'Root_reviewed_closed_report')
 def check():
  for ref in freeze['source_pins']:
   value=(ROOT/ref['path']).read_bytes();require(len(value)==ref['bytes'] and hashlib.sha256(value).hexdigest()==ref['sha256'],'frozen_source_changed')
 check();report=json.loads(reportpath.read_text(encoding='utf8'))
 require(report['state']=='complete_Thread_native47_context_native32_predictions_and_bounded_types_unscored' and report['exit_code']==0 and report['cleanup_verified'] is report['source_post_verified'] is report['ssh_connection_closed'] is True and len(report['audits'])==2 and len(report['closed_maps'])==288,'exact_owned288_closed_before_GT')
 require(not OUTPUT.exists() and not (HERE/'closed-score-once-claim-v1.json').exists(),'preserve_completed_score_no_repeat')
 save('closed-score-once-claim-v1.json',{'created_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'report':pin(reportpath),'source_freeze':pin(FREEZE),'new_model_optimizer_feature_SSH_operations':0})
 helperpath=ROOT/'qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py';helper=ModuleType('_residual32_GT_owned_affinity');helper.__file__=str(helperpath);exec(compile(helperpath.read_bytes(),str(helperpath),'exec'),helper.__dict__)
 sys.path.insert(0,str(ROOT));from mnc_harness.process_runner import _WindowsJob
 job=_WindowsJob();started=time.monotonic();result={'schema_version':1,'purpose':'Thread_D10_headchange_original27GT_postclose_score_only','created_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_freeze':pin(FREEZE),'report':pin(reportpath),'new_backbone_forwards':0,'new_head_inference_tiles':0,'new_optimizer_updates':0,'new_SSH_operations':0}
 try:
  env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
  cmd=[sys.executable,'-B',str(ROOT/'qa-output/thread7b-native-context-head-evaluation-v1/score/score-postclose-originalGT-v1.py'),'--report',str(reportpath),'--output',str(OUTPUT),'--scoring-freeze',str(FREEZE),'--scoring-freeze-sha256',a.freeze_sha256]
  job.start(cmd,env,ROOT,8192);helper.bind_owned_CPU_two_processors(job);result['private_job']=dict(job.evidence);save('owned-CPU-score-start-v1.json',result);job.resume()
  while job.poll() is None:require(not (HERE/'STOP').exists(),'our_STOP');time.sleep(.1)
  result['exit_code']=job.poll()
 finally:
  result['cleanup']=job.cleanup();result['cleanup_verified']=result['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
  try:check();result['source_post_verified']=True
  except Exception as error:result.update(source_post_verified=False,source_error_type=type(error).__name__)
  result['elapsed_wall_seconds']=time.monotonic()-started;result['ended_UTC']=datetime.datetime.now(datetime.timezone.utc).isoformat()
  if OUTPUT.exists():result['score']=pin(OUTPUT)
  save('owned-CPU-score-completion-v1.json',result)
 require(result.get('exit_code')==0 and result['cleanup_verified'] and result['source_post_verified'] and 'score' in result,'actual_GT_score_and_owned_cleanup_required')
 print(json.dumps({'state':'complete_Thread_D10_headchange_original27GT_score','score':result['score'],'cleanup_verified':True,'elapsed_wall_seconds':result['elapsed_wall_seconds']}))
if __name__=='__main__':main()
