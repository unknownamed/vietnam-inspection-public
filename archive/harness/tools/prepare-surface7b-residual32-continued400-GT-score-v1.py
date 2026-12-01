"""After Root closure/review, freeze minimal unchanged GT math plus one new scorer."""
from pathlib import Path
import argparse,hashlib,json
ROOT=Path(__file__).resolve().parents[1];QA=ROOT/'qa-output/surface7b-residual32-continued400-eval864-v1'
def pin(path,absolute=False):
 p=Path(path).resolve();raw=p.read_bytes();return {'path':str(p) if absolute else p.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
def doc(path):return json.loads(Path(path).read_text(encoding='utf8'))
def main():
 p=argparse.ArgumentParser();p.add_argument('--report',required=True);p.add_argument('--report-sha256',required=True);p.add_argument('--Root-approved-scorer-sha256',required=True);a=p.parse_args()
 reportpath=Path(a.report).resolve();report=doc(reportpath);assert pin(reportpath)['sha256']==a.report_sha256 and reportpath.parent==QA
 assert report['state']=='complete_unscored' and report['exit_code']==0 and report['cleanup_verified'] is report['source_post_verified'] is report['ssh_connection_closed'] is True and len(report['audits'])==2 and len(report['closed_maps'])==864
 bindingpath=Path(report['head_binding']['path']);binding=doc(bindingpath);localfreeze=Path(binding['local_CPU_source_freeze']['path']);execution=Path(report['freeze']['path']);sources={}
 def add(ref):
  path=Path(ref['path']);path=path if path.is_absolute() else ROOT/path;actual=pin(path);assert actual['sha256']==ref['sha256'] and actual['bytes']==ref['bytes']
  prior=sources.get(actual['path']);assert prior is None or prior==actual;sources[actual['path']]=actual
 for fp in (execution,localfreeze):
  freeze=doc(fp);assert freeze['review_state']=='Root_reviewed_frozen'
  for ref in freeze['source_pins']:add(ref)
 # Reuse only already reviewed original GT/math dependencies, not prior trial
 # execution sources or model/environment inventories.
 oldoverlay=doc(ROOT/'qa-output/surface7b-paired-head-eval864-v1/CPU-score-source-freeze-v2.json')
 keep={'qa-output/surface7b-hardnegative-head-v1/score-v1.py','qa-output/surface7b-bbox-patch-head-v1/score-v2.py','qa-output/dino-7B-casting-normal-reference-v1/score-v1.py','qa-output/dino-L-surface-normal-reference-v1/cohort.json','qa-output/surface7b-bbox-patch-head-v1/cohort-v1.json','qa-output/surface7b-bbox-patch-head-v1/train-targets-v1.json','qa-output/surface7b-bbox-patch-head-v1/normal-bank-adaptation-v1.json','qa-output/surface7b-patch-head-tail380-v1/Root-score-v2.json','configs/comparison/surface7b-hardnegative-head-v2.plan.json','mnc_harness/contracts.py','mnc_harness/development_data.py','mnc_harness/dino_surface_geometry_v1.py','mnc_harness/evaluation.py','tools/score-dinov3-L-surface-normal-reference-v1.py','configs/data/solidair-surface-v1.records.json','configs/comparison/dinov3-screen32-v1.json','mnc_harness/__init__.py','qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py'}
 selected=[ref for ref in oldoverlay['source_pins'] if ref['path'].replace('\\','/') in keep];assert len(selected)==len(keep)
 for ref in selected:add(ref)
 scorer=ROOT/'tools/score-surface7b-residual32-continued400-eval864-v1.py';assert pin(scorer)['sha256']==a.Root_approved_scorer_sha256
 plan=doc(ROOT/'configs/comparison/surface7b-residual32-continued400-eval864-v1.plan.json');add(plan['matched_control'])
 for path in (execution,localfreeze,reportpath,bindingpath,scorer,Path(__file__),ROOT/'tools/run-owned-surface7b-residual32-continued400-GT-score-v1.py'):add(pin(path))
 overlay={'schema_version':1,'review_state':'Root_reviewed_frozen','purpose':'surface7b_residual32_continued400_eval864_score_v1_overlay','job_id':report['job_id'],'model_execution_freeze':pin(execution,True),'local_training_freeze':pin(localfreeze,True),'closed_report':pin(reportpath,True),'new_model_or_SSH_operations':0,'source_pins':list(sources.values()),'Root_approved_scorer_SHA':a.Root_approved_scorer_sha256,'review_basis':'Root reviewed new singlehead scorer and confirmed exact naturally closed report; unchanged originalGT/math and preserved gatepassing200 operatingpoint control; final400continuation gate fixed.'}
 target=QA/'CPU-score-source-freeze-v1.json'
 with target.open('x',encoding='utf8') as f:json.dump(overlay,f,indent=2);f.write('\n')
 print(json.dumps({'state':'closed_report_score_overlay_prepared_no_score_execution','overlay':pin(target,True),'source_count':len(sources),'ML_SSH':0}))
if __name__=='__main__':main()
