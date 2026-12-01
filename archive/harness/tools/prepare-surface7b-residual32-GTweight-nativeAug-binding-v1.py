"""Prepare one closed CPU200 GTweight metadata binding; no model deserialization."""
from pathlib import Path
import argparse,hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
QA=ROOT/'qa-output/surface7b-residual32-GTweight-nativeAug-local-head-v1'
LOCAL=ROOT/'runtime/surface7b-residual32-GTweight-nativeAug-local-head-v1'


def pin(path):
    p=Path(path);p=p if p.is_absolute() else ROOT/p
    b=p.read_bytes()
    if not p.is_file() or p.is_symlink() or len(b)>16*1024**2:raise ValueError('bounded_regular_binding_input')
    return {'path':str(p.resolve()),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}


def document(ref):
    actual=pin(ref['path'])
    if any(actual[k]!=ref[k] for k in ('sha256','bytes')):raise ValueError('closed_binding_pin_changed')
    return json.loads(Path(actual['path']).read_bytes())


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true')
    for name in ('qualifier-sha256','training-result-sha256','training-freeze-sha256'):p.add_argument('--'+name)
    a=p.parse_args()
    if not a.prepare:return 0
    from mnc_harness import surface7b_residual32_GTweight_nativeAug_binding_v1 as qual
    if pin(ROOT/'mnc_harness/surface7b_residual32_GTweight_nativeAug_binding_v1.py')['sha256']!=a.qualifier_sha256:raise ValueError('Root_reviewed_qualifier_SHA')
    completion_pin=pin(QA/'owned-training-completion-v1.json');completion=document(completion_pin)
    resultref=completion['closed_result'];local=document(resultref)
    if resultref['sha256']!=a.training_result_sha256 or completion['source_freeze']['sha256']!=a.training_freeze_sha256:raise ValueError('Root_actual_closed_training_pins')
    freeze_ref=completion['source_freeze'];freeze=document(freeze_ref)
    planref=pin(ROOT/'configs/training/surface7b-residual32-GTweight-nativeAug-head200-v1.plan.json');plan=document(planref)
    inputsref=pin(QA/'inputs-v1.json');inputs=document(inputsref)
    checkpoint={k:local['head_checkpoint'][k] for k in ('path','sha256','bytes')}
    if any(pin(checkpoint['path'])[k]!=checkpoint[k] for k in ('sha256','bytes')):raise ValueError('small_final200_checkpoint_SHA')
    binding={'schema_version':1,'purpose':qual.PURPOSE,'trial':qual.TRIAL,'architecture':qual.ARCH,'parameter_count':135233,
        'appended_native_positive_rows':1758,'original_rows_preserved':33259,'optimizer_updates_completed':200,'seed':20261017,'row_forward_exposures':7003400,'TRAIN_positive_rows':4553,'negative_rows':30464,
        'TRAIN_positive_photos':43,'TRAIN_original_GT_boxes':56,'positive_sampler':'fullpool_positive_GT_equalweighted_classbalanced_BCE',
        'fixed_statistics_SHA':qual.STATS_SHA,'base_initializer_state_SHA':qual.BASE_INIT_SHA,'initializer_state_SHA':local['head_state_SHA_before'],
        'head_state_SHA':local['head_state_SHA'],'CAL_DEV_used_for_training':False,'local_CPU_cleanup_verified':True,
        'checkpoint':checkpoint,'local_training_result':resultref,'local_CPU_completion':completion_pin,'local_CPU_source_freeze':freeze_ref,
        'training_plan':planref,'original_inputs':inputsref,'architecture_source':pin(ROOT/'mnc_harness/surface7b_residual32_cpu_v1.py'),
        'row_weights_manifest':plan['row_weights'],'row_weights_SHA':local['row_weights_SHA'],'positive_class_denominator':4553,'negative_class_denominator':30464,'class_balance':[.5,.5]}
    contract=qual.qualify_local(binding,local,completion,plan,inputs,freeze)
    out=QA/'head-binding-v1.json'
    with out.open('x',encoding='utf-8') as f:json.dump(binding,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({'state':'qualified_closed_GTweight_CPU200_metadata_only','binding':pin(out),'contract':contract,'checkpoint_deserialization':0,'feature_reads':0}))


if __name__=='__main__':main()
