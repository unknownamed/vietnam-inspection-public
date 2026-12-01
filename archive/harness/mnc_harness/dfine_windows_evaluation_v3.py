"""Final V9 native TRAIN admission; unchanged V2 DEV/scoring arithmetic.

The V8 worker is used solely for the reviewed empty-package source preflight.
The actual V9 parent replays its own full worker, migration and history closure.
"""
from __future__ import annotations
import ast as _ast
import hashlib as _hashlib
from pathlib import Path as _Path

_path=_Path(__file__).resolve().with_name('dfine_windows_evaluation_v2.py')
_raw=_path.read_bytes()
if _hashlib.sha256(_raw).hexdigest()!='bc3f6d41308f8144d54cf5a2121aca7ca47b1d91a02170d660b3cf46bb97cc9e':
    raise ValueError('dfine_windows_dev_fixed_V2_contract_changed')
_tree=_ast.parse(_raw)
class _StageRoot(_ast.NodeTransformer):
    def visit_Constant(self,node):
        if node.value=='runtime/dfine-windows-dev-v2':return _ast.copy_location(_ast.Constant('runtime/dfine-windows-dev-v3'),node)
        return node
_tree=_StageRoot().visit(_tree);_ast.fix_missing_locations(_tree)
exec(compile(_tree,str(_path),'exec'),globals())

SOURCES={'contract':'mnc_harness/dfine_windows_evaluation_v3.py',
    'worker':'mnc_harness/adapters/dfine_windows_prediction_worker_v3.py','parent':'tools/run-dfine-windows-dev-v3.py'}
DEPENDENCIES.pop('train_activation');FIXED_DEPENDENCIES.pop('train_activation')
DEPENDENCIES.update(train_parent='tools/run-dfine-windows-training-v9.py',
    train_contract='mnc_harness/dfine_windows_training_contract_v9.py',
    train_worker='mnc_harness/adapters/dfine_windows_training_worker_v8.py')
FIXED_DEPENDENCIES.update(train_parent='2b7e12a55d5f19b22d9d313d0a1bec817188cebee4c9c5c0d420af22c4d9a56b',
    train_contract='56ca68423d3194fc0f4fd3a2a217673494a589f038a6125a70a2c05186c637c4',
    train_worker='466c780132286084c1141364c72e5e4f15ad4fec5b208d0c364968c49ba30b88')


def registration(v):
    require(type(v) is dict and set(v)=={'schema_version','purpose','review_ref','sources','dependencies','training_report','limits'}
        and type(v['schema_version']) is int and v['schema_version']==1
        and v['purpose']=='reviewed_windows_dfine_V9_completed_DEV175_v3'
        and type(v['review_ref']) is str and v['review_ref'].startswith('repository:') and v['limits']==LIMITS
        and all(type(v['limits'][k]) is type(x) for k,x in LIMITS.items()),'trusted_registration_required')
    for name,expected in (('sources',SOURCES),('dependencies',DEPENDENCIES)):
        require(type(v[name]) is dict and set(v[name])==set(expected),'source_closure_required')
        for role,path in expected.items():
            pin=v[name][role]
            require(type(pin) is dict and set(pin)=={'path','sha256'} and pin['path']==path and sha(pin['sha256']),
                'fixed_source_pin_required')
    require(all(v['dependencies'][k]['sha256']==pin for k,pin in FIXED_DEPENDENCIES.items()),
        'reviewed_V9_native_and_publication_dependencies_required')
    pin=v['training_report'];require(type(pin) is dict and set(pin)=={'path','sha256'} and sha(pin['sha256']),
        'actual_training_report_required')
    path=Path(pin['path'])
    require(path.parent==Path('qa-output/dfine-windows-training-v9')
        and re.fullmatch('[0-9a-f-]{36}-attempt.json',path.name) is not None
        and str(UUID(path.name.removesuffix('-attempt.json')))==path.name.removesuffix('-attempt.json'),
        'fixed_final_V9_training_report_path_required')
    return v


_frozen_score_complete=score_complete


def diagnostic_projection(dataset,batches,*,checkpoint,policy):
    """Trace observed misses to original boxes; never invent critical labels."""
    from types import SimpleNamespace
    from . import dfine_evaluation as shared
    from .evaluation import match_boxes
    clean=set(parse(read(PROJECT/CLEAN_PATH,CLEAN_SHA))['sample_ids']);views={'native_policy':{},'common_top5':{}}
    sources={}
    for batch in batches:
        raw=batch.get('raw')
        if raw is None:raw=read(batch['raw_pin']['path'],batch['raw_pin']['sha256'],64*1024**2)
        value=scoring_projection(raw,checkpoint['sha256'])
        for view in views:
            views[view].update(shared.predictions_from_dfine_result(value,batch['request'],policy,common_top5=view=='common_top5'))
        for row in batch['request']['samples']:
            sources[row['sample_id']]={'raw_prediction_sha256':digest(raw),'batch_index':batch['index'],
                'image_sha256':row['image_sha256']}
    output={}
    labels=dataset.trusted_labels('DEV')
    for view,predictions in views.items():
        rows=[]
        for label in labels:
            prediction=predictions[label.sample_id]
            targets=tuple(SimpleNamespace(box=box.normalized_box()) for box in label.boxes)
            matched=match_boxes(prediction.boxes,targets,.5);by_target={target:pred for pred,target in matched}
            def value(box):return {'x':box.x,'y':box.y,'width':box.width,'height':box.height}
            ground_truth=[{'index':index,'source_class':box.source_class,'bbox':value(box.normalized_box()),
                'normalized_area':box.normalized_box().width*box.normalized_box().height,
                'matched_prediction_index':by_target.get(index)} for index,box in enumerate(label.boxes)]
            rows.append({'sample_id':label.sample_id,'group_id':label.group_id,'common_clean_member':label.sample_id in clean,
                'ground_truth_defective':label.is_defect,'predicted_defective':prediction.image_defective,
                'image_miss':bool(label.is_defect and not prediction.image_defective),
                'normal_false_positive':bool(not label.is_defect and prediction.image_defective),
                'ground_truth_boxes':ground_truth,'predicted_boxes':[value(box) for box in prediction.boxes],
                'unmatched_ground_truth_indices':[index for index in range(len(label.boxes)) if index not in by_target],
                'source':sources[label.sample_id]})
        output[view]=rows
    return {'scope':'exposed_development_error_analysis','coordinate_system':'normalized_xywh','IoU':.5,
        'critical_severity_ground_truth_available':False,'shooting_condition_ground_truth_available':False,
        'small_defects_can_be_sorted_by_observed_normalized_GT_area':True,'views':output}


def score_complete(dataset,batches,*,checkpoint,policy):
    result=_frozen_score_complete(dataset,batches,checkpoint=checkpoint,policy=policy)
    result['error_analysis']=diagnostic_projection(dataset,batches,checkpoint=checkpoint,policy=policy)
    return result
