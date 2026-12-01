"""Materialize one exact actual failed+tail score closure after Root closure notice."""
from pathlib import Path
from types import ModuleType
import argparse,hashlib,json
ROOT=Path(__file__).resolve().parents[1];QA=ROOT/'qa-output/surface7b-fullpool-paired-head-eval864-v1'
def pin(p,absolute=False):
 p=Path(p).resolve();b=p.read_bytes();assert len(b)<24*1024**2
 return {'path':str(p) if absolute else p.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
def doc(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def save(p,d):
 with p.open('x',encoding='utf-8') as f:json.dump(d,f,indent=2,ensure_ascii=False);f.write('\n')
def main():
 p=argparse.ArgumentParser();p.add_argument('--tail-report',required=True);p.add_argument('--tail-report-sha256',required=True);p.add_argument('--Root-approved-scorer-sha256',required=True);a=p.parse_args()
 tailpath=Path(a.tail_report).resolve();tail=doc(tailpath);assert pin(tailpath)['sha256']==a.tail_report_sha256 and tail['state']=='complete_missing_tail_unscored' and tail['cleanup_verified'] is tail['source_post_verified'] is tail['ssh_connection_closed'] is True
 oldpath=QA/'00000000-0000-4000-8000-3054ba1e709b.json';invpath=QA/'Root-closed-partial-inventory-v1.json';manifestpath=QA/'missing-tail-manifest-v1.json';downloadpath=QA/'Root-closed-map-download-v1.json'
 for path,sha in [(oldpath,'096e86397d0afc3e5283658ce86d5ab69c570493add69d8253d1e8be2168effd'),(invpath,'5a39d07022dc656222ddb211570c5b53dbcf071759c0494d67d096e2a076feb3'),(manifestpath,'ab0fb333dd5cfcce96f905a91fe98d381f8c7008d9adba4965bf5890130afb86'),(downloadpath,'f011d2ef88736e3cde6863c5d86b0f42b11340ed37e99d9c1ea14d3e4013d880')]:assert pin(path)['sha256']==sha
 transfer=doc(downloadpath);assert transfer['state']=='complete_closed_original_map_bytes_SHA_verified' and transfer['ssh_closed'] is True and transfer['new_ML']==transfer['remote_mutations']==transfer['feature_payload_bytes']==0
 closure={'schema_version':1,'purpose':'surface7B_fullpool_failed_plus_tail_aggregate_closure_v1','original_job_id':'00000000-0000-4000-8000-3054ba1e709b','original_failed_report':pin(oldpath,True),'closed_partial_inventory':pin(invpath,True),'tail_manifest':pin(manifestpath,True),'tail_report':pin(tailpath,True),'reused_map_transfer_receipt':pin(downloadpath,True),'reused_closed_maps':transfer['records'],'original_failed_report_not_rewritten':True,'original_head_attempts':'unknown; unique saved map counts are not attempted computation counts'}
 aggpath=ROOT/'mnc_harness/surface7b_fullpool_tail_aggregate_binding_v1.py';agg=ModuleType('_prepare_aggregate_metadata');exec(compile(aggpath.read_bytes(),str(aggpath),'exec'),agg.__dict__);manifest=doc(manifestpath);inventory=doc(invpath);inputs=doc(ROOT/'qa-output/surface7b-hardnegative-eval864-v1/inputs-v1.json');raw=doc(tail['closed_worker_result']['path']);budget=agg.qualify_tail(tail,raw,manifest,inventory,inputs);merged=agg.merged_map_refs(closure,manifest,tail,raw);assert all(len(v)==864 for v in merged.values())
 sources={}
 def add(ref):
  now=pin(ROOT/ref['path']);assert now['sha256']==ref['sha256'] and now['bytes']==ref['bytes']
  if now['path'] in sources:assert sources[now['path']]==now
  sources[now['path']]=now
 freezepaths=[QA/'Root-source-freeze-v1.json',Path(tail['freeze']['path']),ROOT/'qa-output/surface7b-fullpool-paired-local-head-v1/Root-source-freeze-v1.json']
 for fp in freezepaths:
  f=doc(fp);assert f['review_state']=='Root_reviewed_frozen'
  for ref in f['source_pins']:add(ref)
 oldoverlay=doc(ROOT/'qa-output/surface7b-paired-head-eval864-v1/CPU-score-source-freeze-v2.json')
 keep={'qa-output/surface7b-hardnegative-head-v1/score-v1.py','qa-output/surface7b-bbox-patch-head-v1/score-v2.py','qa-output/dino-7B-casting-normal-reference-v1/score-v1.py','qa-output/dino-L-surface-normal-reference-v1/cohort.json','qa-output/surface7b-bbox-patch-head-v1/cohort-v1.json','qa-output/surface7b-bbox-patch-head-v1/train-targets-v1.json','qa-output/surface7b-bbox-patch-head-v1/normal-bank-adaptation-v1.json','qa-output/surface7b-patch-head-tail380-v1/Root-score-v2.json','configs/comparison/surface7b-hardnegative-head-v2.plan.json','mnc_harness/contracts.py','mnc_harness/development_data.py','mnc_harness/dino_surface_geometry_v1.py','mnc_harness/evaluation.py','tools/score-dinov3-L-surface-normal-reference-v1.py','configs/data/solidair-surface-v1.records.json','configs/comparison/dinov3-screen32-v1.json','mnc_harness/__init__.py','qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py'}
 selected=[ref for ref in oldoverlay['source_pins'] if ref['path'].replace('\\','/') in keep];assert len(selected)==len(keep)
 for ref in selected:add(ref)
 scorer=ROOT/'tools/score-surface7b-fullpool-failed-plus-tail-v3.py';assert pin(scorer)['sha256']==a.Root_approved_scorer_sha256
 closurepath=QA/'Root-missing-tail-aggregate-closure-v1.json';save(closurepath,closure)
 for path in freezepaths+[oldpath,invpath,manifestpath,downloadpath,tailpath,closurepath,aggpath,scorer,Path(__file__),ROOT/'tools/run-owned-surface7b-fullpool-aggregate-GT-score-v1.py',ROOT/'tools/score-surface7b-fullpool-aggregate-both-child-v1.py']:
  q=pin(path);sources[q['path']]=q
 overlay={'schema_version':1,'review_state':'Root_reviewed_frozen','purpose':'surface7b_fullpool_failed_plus_tail_aggregate_score_v1_overlay','aggregate_closure':pin(closurepath,True),'original_job_id':closure['original_job_id'],'tail_job_id':tail['job_id'],'model_execution_freezes':[pin(f,True) for f in freezepaths[:2]],'local_training_freeze':pin(freezepaths[2],True),'new_model_or_SSH_operations':0,'source_pins':list(sources.values()),'exact_unique_maps_per_head':864,'actual_tail_budget':budget,'original_failure_not_rewritten':True,'review_basis':'Root reviewed new aggregate scorer/source closure and notified exact closed tail report; same frozen original GT/math, metadata and original+tail map provenance only.'}
 out=QA/'CPU-score-source-freeze-v1.json';save(out,overlay);print(json.dumps({'closure':pin(closurepath,True),'overlay':pin(out,True),'source_count':len(sources),'actual_tail_budget':budget,'model_inference_or_GT_scoring_now':0}))
if __name__=='__main__':main()
