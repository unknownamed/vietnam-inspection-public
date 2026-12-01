"""Pure original-GT/policy scoring contract; no model, images or ML runtime."""
import importlib.util
from pathlib import Path


def test_internal_original_source0_pixel_boxes_and_fixed_selection():
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('fresh_coco_internal_score_contract',
        root/'tools/rtdetr-r18-fresh-coco-eval-helper-v1.py')
    helper = importlib.util.module_from_spec(spec); spec.loader.exec_module(helper)
    rows = [
        {'sample_id': 'positive', 'width': 1024, 'height': 1024, 'is_defect': True,
         'decoded_pixel_sha256': 'a'*64, 'boxes': [{'source_class': 0, 'xyxy': [256., 256., 512., 512.]}]},
        {'sample_id': 'normal', 'width': 1024, 'height': 1024, 'is_defect': False,
         'decoded_pixel_sha256': 'b'*64, 'boxes': []}]
    # A 256px image offset plus a native256px box produces the original GT.
    box = helper.project_box(rows[0], [256, 256, 768, 768], [0., 0., 256., 256.])
    assert box == [.25, .25, .5, .5]
    predictions = [
        {'sample_id': 'positive', 'detections': [{'bbox': box, 'score': .8, 'model_class': 1}]},
        {'sample_id': 'normal', 'detections': []}]
    scored, auc = helper._score_after_prediction(rows, predictions, 'c'*64)
    assert scored['complete'] and scored['counts']['tp'] == scored['counts']['tn'] == 1
    assert scored['counts']['fp'] == scored['counts']['fn'] == 0
    assert scored['counts']['matched_instances'] == scored['counts']['ground_truth_instances'] == 1
    assert scored['metrics']['per_source_class_location_recall'] == [
        {'source_class': 0, 'matched': 1, 'total': 1, 'recall': 1.}]
    assert scored['ground_truth_source_class_unchanged'] is True
    assert auc == 1. and helper.internal_selection_key(scored, 200) == [1., 1., 0, 200]
    assert helper.internal_selection_key(scored, 600) > helper.internal_selection_key(scored, 200)
    assert scored['independent_final_test'] is False and scored['thresholds_fitted'] is False
