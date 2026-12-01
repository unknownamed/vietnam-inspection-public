"""Close exactly the saved95 + successful769 tail; preserve failed cost/profile."""
from pathlib import Path
import argparse,hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
QA=ROOT/'qa-output/surface7b-residual32-GTweight-aggregate-v1'
ORIGINAL=ROOT/'qa-output/surface7b-residual32-GTweight-eval864-v1'
TAIL=ROOT/'qa-output/surface7b-residual32-GTweight-missing-tail-v1'


def pin(p,absolute=False):
    p=Path(p);p=p if p.is_absolute() else ROOT/p;p=p.resolve();raw=p.read_bytes()
    if not p.is_file() or p.is_symlink() or len(raw)>24*1024**2:raise ValueError('bounded_aggregate_input')
    return {'path':str(p) if absolute else p.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}


def doc(p):return json.loads(Path(p).read_bytes())
def save(p,d):
    with p.open('x',encoding='utf-8') as f:json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False)


def main():
    a=argparse.ArgumentParser();a.add_argument('--tail-report',required=True);a.add_argument('--tail-report-sha256',required=True)
    a.add_argument('--Root-approved-scorer-sha256',required=True);a.add_argument('--chain-freeze-sha256',required=True);x=a.parse_args()
    chainpath=QA/'Root-chain-source-freeze-v1.json';chain=doc(chainpath);assert pin(chainpath)['sha256']==x.chain_freeze_sha256 and chain['review_state']=='Root_reviewed_frozen'
    tailpath=Path(x.tail_report).resolve();tail=doc(tailpath);assert pin(tailpath)['sha256']==x.tail_report_sha256 and tailpath.parent==TAIL and tail['state']=='complete_missing_tail_unscored' and tail['exit_code']==0 and all(tail[k] is True for k in ('cleanup_verified','source_post_verified','ssh_connection_closed')) and len(tail['audits'])==2
    oldpath=ORIGINAL/'00000000-0000-4000-8000-e626368b526c.json';invpath=ORIGINAL/'closed-partial95-inventory-v1.json';mpath=TAIL/'tail-manifest-v1.json'
    assert pin(oldpath)['sha256']=='83ebdf39eb142c17a95f20f081316953400312d7e0ba381597e0948718d33f96' and pin(invpath)['sha256']=='1552ab300f0f57e258c2deaac936488761616ee966fd5fcf6b71374f4cb44558' and pin(mpath)['sha256']=='22c20f3f3f5a34fc91bd95197b5bcf7d25ad5028ed84d798a211065520a95df7'
    inventory=doc(invpath);manifest=doc(mpath)
    closure={'schema_version':1,'purpose':'surface7B_GTweight_failed_plus_tail_aggregate_closure_v1','original_job_id':manifest['original_job_id'],
        'original_failed_report':pin(oldpath,True),'closed_partial_inventory':pin(invpath,True),'tail_manifest':pin(mpath,True),'tail_report':pin(tailpath,True),
        'reused_closed_maps':inventory['completed'],'original_failed_report_not_rewritten':True,'original_head_attempts':'unknown beyond95 saved; failed79.015seconds retained',
        'mixed_profile':manifest['profile'],'official_unique_maps':864,'diagnostic_reference_maps_included':False}
    from mnc_harness import surface7b_GTweight_tail_aggregate_binding_v1 as agg
    raw=doc(tail['closed_worker_result']['path']);inputs=doc(ROOT/'qa-output/surface7b-hardnegative-eval864-v1/inputs-v1.json')
    budget=agg.qualify_tail(tail,raw,manifest,inventory,inputs);merged=agg.merged_map_refs(closure,manifest,tail,raw);assert len(merged)==864
    sources={}
    def add(ref):
        actual=pin(ref['path']);assert all(actual[k]==ref[k] for k in ('sha256','bytes'))
        previous=sources.get(actual['path']);assert previous is None or previous==actual;sources[actual['path']]=actual
    old=doc(oldpath);binding=doc(tail['head_binding']['path']);trainfreeze=Path(binding['local_CPU_source_freeze']['path']);trainfreeze=trainfreeze if trainfreeze.is_absolute() else ROOT/trainfreeze
    freezes=[Path(old['freeze']['path']),Path(tail['freeze']['path']),trainfreeze,chainpath]
    for fp in freezes:
        frozen=doc(fp);assert frozen['review_state']=='Root_reviewed_frozen'
        for ref in frozen['source_pins']:add(ref)
    prior=doc(ROOT/'qa-output/surface7b-paired-head-eval864-v1/CPU-score-source-freeze-v2.json')
    keep={'qa-output/surface7b-hardnegative-head-v1/score-v1.py','qa-output/surface7b-bbox-patch-head-v1/score-v2.py','qa-output/dino-7B-casting-normal-reference-v1/score-v1.py','qa-output/dino-L-surface-normal-reference-v1/cohort.json','qa-output/surface7b-bbox-patch-head-v1/cohort-v1.json','qa-output/surface7b-bbox-patch-head-v1/train-targets-v1.json','qa-output/surface7b-bbox-patch-head-v1/normal-bank-adaptation-v1.json','qa-output/surface7b-patch-head-tail380-v1/Root-score-v2.json','configs/comparison/surface7b-hardnegative-head-v2.plan.json','mnc_harness/contracts.py','mnc_harness/development_data.py','mnc_harness/dino_surface_geometry_v1.py','mnc_harness/evaluation.py','tools/score-dinov3-L-surface-normal-reference-v1.py','configs/data/solidair-surface-v1.records.json','configs/comparison/dinov3-screen32-v1.json','mnc_harness/__init__.py','qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py'}
    selected=[r for r in prior['source_pins'] if r['path'].replace('\\','/') in keep];assert len(selected)==len(keep)
    for ref in selected:add(ref)
    evalplan=doc(ROOT/'configs/comparison/surface7b-residual32-GTweight-eval864-v1.plan.json');add(evalplan['matched_control'])
    scorer=ROOT/'tools/score-surface7b-GTweight-failed-plus-tail-v1.py';assert pin(scorer)['sha256']==x.Root_approved_scorer_sha256
    closurepath=QA/'Root-missing-tail-aggregate-closure-v1.json';save(closurepath,closure)
    for p in freezes+[oldpath,invpath,mpath,tailpath,closurepath,scorer,Path(__file__),ROOT/'mnc_harness/surface7b_GTweight_tail_aggregate_binding_v1.py',ROOT/'tools/run-owned-surface7b-GTweight-aggregate-GT-score-v1.py',ROOT/'tools/score-surface7b-GTweight-aggregate-child-v1.py']:add(pin(p))
    overlay={'schema_version':1,'review_state':'Root_reviewed_frozen','purpose':'surface7b_GTweight_failed_plus_tail_aggregate_score_v1_overlay','aggregate_closure':pin(closurepath,True),
        'original_job_id':manifest['original_job_id'],'tail_job_id':tail['job_id'],'model_execution_freezes':[pin(p,True) for p in freezes[:2]],'local_training_freeze':pin(trainfreeze,True),
        'new_model_or_SSH_operations':0,'source_pins':list(sources.values()),'exact_unique_official_maps':864,'actual_tail_budget':budget,'actual_tail_head_calls':770,'diagnostic_reference_calls':1,'diagnostic_excluded_from_CALcut_GT':True,'original_failure_not_rewritten':True}
    target=QA/'CPU-score-source-freeze-v1.json';save(target,overlay);print(json.dumps({'closure':pin(closurepath,True),'overlay':pin(target,True),'new_ML_or_GT_scoring_now':0}))


if __name__=='__main__':main()
