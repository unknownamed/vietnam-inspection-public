"""Reviewed fixed FULLPOOL scorer twice, original GT only; no model/feature/runtime IO."""
from pathlib import Path
import argparse,json,runpy,sys,time

ROOT=Path(__file__).resolve().parents[1];HERE=ROOT/'qa-output/surface7b-fullpool-paired-head-eval864-v1'

def main():
 p=argparse.ArgumentParser();p.add_argument('--aggregate-closure',required=True);p.add_argument('--aggregate-closure-sha256',required=True);p.add_argument('--scoring-freeze',required=True);p.add_argument('--scoring-freeze-sha256',required=True);a=p.parse_args()
 target=ROOT/'tools/score-surface7b-fullpool-failed-plus-tail-v3.py';started=time.monotonic();cpu=time.process_time()
 for tag,trial in (('B','FULLPOOL_patchBCE'),('G','FULLPOOL_groupMAXBCE')):
  sys.argv=[str(target),'--trial',trial,'--aggregate-closure',a.aggregate_closure,'--aggregate-closure-sha256',a.aggregate_closure_sha256,'--output',str(HERE/('Root-'+tag+'-score-v1.json')),'--scoring-freeze',a.scoring_freeze,'--scoring-freeze-sha256',a.scoring_freeze_sha256]
  try:runpy.run_path(str(target),run_name='__main__')
  except BaseException as error:
   if not isinstance(error,SystemExit) or error.code not in (None,0):
    with (HERE/('CPU-score-'+tag+'-failure-v1.json')).open('x',encoding='utf8') as f:json.dump({'trial':trial,'error_type':type(error).__name__,'error':str(error)[:500]},f)
   raise

 with (HERE/'closed-score-both-child-completion-v1.json').open('x',encoding='utf8') as f:json.dump({'state':'both_fixed_GT_scores_returned','wall_seconds':time.monotonic()-started,'CPU_process_seconds':time.process_time()-cpu,'new_model_inference':0,'new_optimizer_steps':0},f)

if __name__=='__main__':main()
