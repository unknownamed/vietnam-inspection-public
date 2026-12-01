"""One exact-owned CPU2/8GiB Windows Job for reviewed failed-plus-tail FULLPOOL GT scoring."""
from pathlib import Path
from types import ModuleType
import argparse,datetime,hashlib,json,os,sys,time

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'qa-output/surface7b-fullpool-paired-head-eval864-v1'
FREEZE=HERE/'CPU-score-source-freeze-v1.json'
CLOSURE=HERE/'Root-missing-tail-aggregate-closure-v1.json'

def require(v,c):
 if v is not True:raise ValueError('paired_owned_GT_score_'+c)
def pin(p):
 raw=p.read_bytes();return {'path':str(p.resolve()),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
def save(name,value):
 with (HERE/name).open('x',encoding='utf8') as f:json.dump(value,f,indent=2);f.write('\n')

def main():
 a=argparse.ArgumentParser();a.add_argument('--freeze-sha256',required=True);args=a.parse_args();raw=FREEZE.read_bytes();require(hashlib.sha256(raw).hexdigest()==args.freeze_sha256,'exact_Root_approved_score_overlay');freeze=json.loads(raw);require(freeze['review_state']=='Root_reviewed_frozen' and freeze['purpose']=='surface7b_fullpool_failed_plus_tail_aggregate_score_v1_overlay','Root_reviewed')
 def check():
  for ref in freeze['source_pins']:
   raw=(ROOT/ref['path']).read_bytes();require(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],'immutable_source_changed')
 check();require(pin(CLOSURE)==freeze['aggregate_closure'],'exact_aggregate_closure');d=json.loads(CLOSURE.read_text(encoding='utf8'));tail=json.loads(Path(d['tail_report']['path']).read_text(encoding='utf8'));require(tail['state']=='complete_missing_tail_unscored' and tail['cleanup_verified'] is tail['source_post_verified'] is tail['ssh_connection_closed'] is True and len(tail['audits'])==2,'actual_tail_closed_before_GT')
 require(not (HERE/'closed-score-both-once-claim-v1.json').exists() and all(not (HERE/('Root-'+t+'-score-v1.json')).exists() for t in ('B','G')),'no_duplicate_final_score')
 save('closed-score-both-once-claim-v1.json',{'created_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'aggregate_closure':pin(CLOSURE),'freeze':pin(FREEZE),'new_model_optimizer_backbone_or_SSH_operations':0,'natural_wall_limit':None})
 helperpath=ROOT/'qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py';helper=ModuleType('_paired_GT_owned_affinity');helper.__file__=str(helperpath);exec(compile(helperpath.read_bytes(),str(helperpath),'exec'),helper.__dict__)
 sys.path.insert(0,str(ROOT));from mnc_harness.process_runner import _WindowsJob
 job=_WindowsJob();started=time.monotonic();result={'schema_version':1,'purpose':'paired_final_same_originalGT_failed_plus_tail_FULLPOOL_score_only','created_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_freeze':pin(FREEZE),'aggregate_closure':pin(CLOSURE),'new_backbone_forwards':0,'new_head_inference_tiles':0,'new_optimizer_updates':0,'new_SSH_operations':0}
 try:
  env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
  cmd=[sys.executable,'-B',str(ROOT/'tools/score-surface7b-fullpool-aggregate-both-child-v1.py'),'--aggregate-closure',str(CLOSURE),'--aggregate-closure-sha256',freeze['aggregate_closure']['sha256'],'--scoring-freeze',str(FREEZE),'--scoring-freeze-sha256',args.freeze_sha256]
  job.start(cmd,env,ROOT,8192);helper.bind_owned_CPU_two_processors(job);result['private_job']=dict(job.evidence);save('owned-CPU-score-both-start-v1.json',result);job.resume()
  while job.poll() is None:
   require(not (HERE/'STOP').exists(),'our_STOP');time.sleep(.1)
  result['exit_code']=job.poll()
 finally:
  result['cleanup']=job.cleanup();result['cleanup_verified']=result['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
  try:check();result['source_post_verified']=True
  except Exception as error:result.update(source_post_verified=False,source_error_type=type(error).__name__)
  result['elapsed_wall_seconds']=time.monotonic()-started;result['ended_UTC']=datetime.datetime.now(datetime.timezone.utc).isoformat();result['scores']={t:pin(HERE/('Root-'+t+'-score-v1.json')) for t in ('B','G') if (HERE/('Root-'+t+'-score-v1.json')).exists()};save('owned-CPU-score-both-completion-v1.json',result)
 require(result.get('exit_code')==0 and result['cleanup_verified'] and result['source_post_verified'] and set(result['scores'])=={'B','G'},'both_actual_fixed_GT_scores_complete')
 print(json.dumps({'state':'complete_scored_both_originalGT','cleanup_verified':result['cleanup_verified'],'elapsed_wall_seconds':result['elapsed_wall_seconds'],'scores':result['scores']}))

if __name__=='__main__':main()
