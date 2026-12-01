"""Scalar mathematics, real fixed metadata and synthetic outputs; no ML calls."""
from copy import deepcopy
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import struct
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import patchcore as p
from mnc_harness.adapters import patchcore_worker as worker
from mnc_harness import patchcore_evaluation as bridge
from mnc_harness.evaluation import EvaluationPrediction, FilePin

PROJECT = Path(__file__).resolve().parents[1]


def pin(path, value):
    raw = value if isinstance(value, bytes) else json.dumps(value, allow_nan=False).encode()
    path.write_bytes(raw)
    return FilePin(path=path.resolve(), sha256=hashlib.sha256(raw).hexdigest())


def cohort():
    return FilePin(path=PROJECT / "configs/data/solidair-surface-v1.manifest.json", sha256=p.DATASET_SHA256)


def test_real_fixed_registry_only499_train_normals_and_175_dev():
    manifest, records = p.load_cohort(cohort()); members = p.membership(manifest, records)
    assert (len(members["fit"]), len(members["dev"])) == (499, 175)
    assert members["fit"] == sorted(members["fit"], key=lambda r:r["sample_id"])
    assert set(members["fit"][0]) == {"sample_id", "image_sha256", "decoded_pixel_sha256", "width", "height"}
    assert not ({r["image_sha256"] for r in members["fit"]} & {r["image_sha256"] for r in members["dev"]})
    assert manifest.publisher_split == "unassigned" and manifest.physical_identity_verified is False
    requests = p.make_requests(members, PROJECT / "runtime/patchcore-future-owned/images")
    assert len(requests) == 25 and all(len(r["samples"]) == 7 for r in requests)
    assert not any(k in json.dumps(requests) for k in ('"is_defect"','"boxes"','"group_id"','"annotation"','"source_sample_id"'))
    assert worker.readiness()["ready"] is False


def test_fullpool_storage_budget_has_no_reservoir_or_fixed4096_cap():
    m,r=p.load_cohort(cohort()); plan=p.storage_plan(p.membership(m,r))
    assert plan["feature_rows"] == 798400 and plan["selected_rows"] == 7984
    assert plan["full_feature_bytes"] == 3270246400
    assert plan["projection_bytes"] == 408780800 and plan["bank_bytes"] == 32702464
    assert plan["gpu_or_runtime_feasibility_verified"] is False
    assert plan["minimum_disk_free_bytes"] == 20891598848


def test_pinned_official_math_recipe_and_v2_weight_difference_are_explicit():
    recipe=p.PatchcoreRecipe()
    assert (recipe.image_size,recipe.pretrain_dimension,recipe.target_dimension)==(320,1024,1024)
    assert (recipe.seed,recipe.nearest_neighbors,recipe.patch_size,recipe.projection_dimension)==(22,1,3,128)
    assert "V2_not_historical" in recipe.pretrained_variant
    assert recipe.image_reweighting == "none_in_pinned_fcaa92_predict_path"
    assert recipe.score_normalization == "none"
    for changes in ({"seed":True},{"target_dimension":384},{"coreset_denominator":200},{"score_normalization":"eval_minmax"}):
        with pytest.raises(ValueError): replace(recipe,**changes)


def test_official_pool_bins_and_per_layer_before_flatten_order():
    assert p.adaptive_mean([1,2,3,4,5],3)==[1.5,3,4.5]
    assert p.adaptive_mean([2,6],4)==[2,2,6,6]
    # Layer widths differ. Reducing concatenated maps first gives a different
    # feature, as does old spatial-average-then-concat1536 behavior.
    actual=p.aggregate_patches([[0,2,4,6,8],[20,24]],pretrain_dimension=3,target_dimension=2)
    assert actual == pytest.approx([4,22])
    assert actual != p.adaptive_mean([0,2,4,6,8,20,24],2)


def test_exact_squared_l2_not_l2_probability_minmax_or_reweighted_score():
    bank=[[0,0],[3,4],[10,10]]; queries=[[0,4],[3,0]]
    assert p.nearest_squared(queries,lambda:[bank])==[(9,(1,)),(9,(0,))]
    assert p.nearest_squared(queries,lambda:[[bank[0]],bank[1:]],2)==[(12.5,(1,0)),(12.5,(0,1))]
    assert max(v for v,_ in p.nearest_squared(queries,lambda:[bank])) == 9 > 1


def test_zero_padded_patch_alignment_before_pooling_preserves_patch_axes():
    first=p.patchify_reference([[[1,2],[3,4]]]); second=p.patchify_reference([[[10]]])
    assert first[0][0] == [0,0,0,0,1,2,0,3,4]
    aligned=p.align_patch_reference(second,2,2)
    assert aligned[0][0] == aligned[1][1] == [0,0,0,0,10,0,0,0,0]
    assert p.aggregate_patches([first[0][0],aligned[0][0]],9,9) == [0,0,1.5,1.5,2,0,5,0,0]
    assert p.align_patch_reference([[[0],[2]],[[4],[6]]],4,4)[1][1] == [1.5]


def test_exact_neighbor_blocks_and_ties_preserve_original_index():
    assert p.nearest_squared([[1]],lambda:[[[0]],[[2]],[[8]]])==[(1,(0,))]
    with pytest.raises(ValueError):p.nearest_squared([[1]],lambda:[])
    with pytest.raises(ValueError):p.nearest_squared([[float('inf')]],lambda:[[[1]]])


def test_approximate_greedy_official_mean_start_then_farthest_min_update():
    rows=[[0],[2],[3],[9],[12]]
    # Initial mean distance to start0 and start4: [6,6,6,6,6]. First index0.
    # min update -> [0,2,3,6,6], select3, then [0,2,3,0,3], select2.
    assert p.approximate_greedy_indices(rows,starts=[0,4],count=3)==[0,3,2]
    # Official ties can reselect0 when all features coincide: preserve, do not
    # secretly introduce a diversity heuristic or higher feature budget.
    assert p.approximate_greedy_indices([[1],[1]],starts=[0],count=2)==[0,0]


def test_float_bank_is_actual_plain_bytes_and_chunk_invariant(tmp_path):
    path=tmp_path/'bank.f32';path.write_bytes(struct.pack('<6f',0,0,3,4,10,10))
    reader=p.FloatFeatureFile(path,2,expected_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    assert reader.rows==3
    assert p.nearest_squared([[0,4]],lambda:reader.blocks(1))==p.nearest_squared([[0,4]],lambda:reader.blocks(3))
    path.write_bytes(b'bad')
    with pytest.raises(ValueError):p.FloatFeatureFile(path,2)


def test_full_original_coordinate_inverse_keeps_all_four_edges():
    box=p.original_box_from_model_xyxy([0,0,320,320],2448,2048)
    assert (box.x,box.y,box.width,box.height)==(0,0,1,1)
    box=p.original_box_from_model_xyxy([80,32,160,128],2448,2048)
    assert (box.x*2448,box.y*2048,box.width*2448,box.height*2048)==pytest.approx((612,204.8,612,614.4))


def policy(tmp_path):
    evidence={"source":"exposed_DEV175_development_selection","score_kind":p.SCORE_KIND,
        "image_threshold":9.0,"region_threshold":4.0,"dataset_manifest_sha256":p.DATASET_SHA256,
        "calibration_qualified":False,"final_qualified":False,"test_used":False,"bank_sha256":'d'*64,
        "separate_calibration_used":False,"dev_labels_used":True}
    return p.RawThresholdPolicy(9.,4.,evidence["source"],pin(tmp_path/'threshold.json',evidence))


def request():
    identity='a'*64
    return {"schema_version":1,"role":"OPAQUE_IMAGES_ONLY","samples":[{"sample_id":identity,
        "image_path":str(PROJECT/'runtime/owned'/f'{identity}.image'),"image_sha256":'b'*64,
        "decoded_pixel_sha256":'c'*64,"width":32,"height":32}]}


def raw_result():
    return {"schema_version":1,"recipe_sha256":p.PatchcoreRecipe().fingerprint,"bank_sha256":'d'*64,
        "source_labels_supplied_to_model":False,"score_kind":p.SCORE_KIND,"normalization":"none",
        "samples":{'a'*64:{"image_sha256":'b'*64,"image_score":9.,"tile_scores":[9.],
            "score_grid":[[5,0,0,6],[0,0,0,0],[0,0,0,0],[7,0,0,8]]}}}


def test_raw_distance_projection_regions_original_geometry_no_confidence(tmp_path):
    prediction=p.predictions_from_result(raw_result(),request(),policy(tmp_path),bank_sha256='d'*64)['a'*64]
    assert prediction.image_defective is True and len(prediction.boxes)==4
    assert prediction.boxes[0].x==.75 and prediction.boxes[0].y==.75
    assert 'confidence' not in prediction.model_dump()


@pytest.mark.parametrize('change',[
    lambda value:value.update(normalization='dev_minmax'),
    lambda value:value.update(source_labels_supplied_to_model=True),
    lambda value:value.update(probability=.9),
    lambda value:value['samples']['a'*64].update(image_score=.9),
    lambda value:value['samples']['a'*64].update(tile_scores=[9.,8.]),
    lambda value:value['samples']['a'*64]['score_grid'][0].__setitem__(0,float('nan')),
    lambda value:value['samples']['a'*64].update(image_score=True),
    lambda value:value['samples'].clear(),
])
def test_invalid_or_partial_raw_result_never_yields_decision(change,tmp_path):
    value=raw_result();change(value)
    with pytest.raises(ValueError):p.predictions_from_result(value,request(),policy(tmp_path),bank_sha256='d'*64)


def test_labels_cannot_enter_worker_request(tmp_path):
    value=request();value['samples'][0]['boxes']=[]
    with pytest.raises(ValueError):p.predictions_from_result(raw_result(),value,policy(tmp_path),bank_sha256='d'*64)


def test_missing_calibration_or_test_based_threshold_never_becomes_probability(tmp_path):
    original=policy(tmp_path)
    assert original.calibrated_probability is False
    with pytest.raises(ValueError):replace(original,source='TEST_selected').verify()
    with pytest.raises(ValueError):replace(original,image_threshold=True).verify()


def test_same_real_full175_and_clean157_gt_scorer_counts_and_missing_blocks():
    dataset=p.PinnedDevLabels(cohort());labels=dataset.trusted_labels('DEV')
    predictions={r.sample_id:EvaluationPrediction(image_defective=r.is_defect,boxes=tuple(b.normalized_box() for b in r.boxes)) for r in labels}
    clean=FilePin(path=PROJECT/'configs/comparison/common-clean-dev.json',sha256=p.CLEAN_SHA256)
    result=p.score_complete_dev(dataset,predictions,clean)
    assert result['full175']['counts']['tp']==53 and result['full175']['counts']['matched_instances']==93
    assert result['clean157']['counts']['tp']==35 and result['clean157']['counts']['matched_instances']==59
    assert result['full175']['counts']['tn']==122 and result['confidence'] is None
    assert result['execution_verified_by_this_function'] is False and result['factory_qualified'] is False
    predictions.pop(next(iter(predictions)))
    result=p.score_complete_dev(dataset,predictions,clean)
    assert result['full175']['complete'] is False and result['full175']['metrics'] is None and result['clean157'] is None


def test_independent_executor_proof_rejects_event_or_unknown_cleanup():
    expected=bridge.PatchcoreExecutionExpectation('a'*64,'b'*64,'c'*64,'d'*64)
    proof=bridge.VerifiedPatchcoreExecution(expected.fingerprint,'explicit-fixture',str(uuid4()),12,345,str(PROJECT/'runtime/owned'),0,0,0,True,True,True,True,True)
    bridge._execution(proof,expected)
    for changed in ({'remaining_processes':True},{'payload_cleanup_verified':None},{'runtime_verified':False},{'expectation_sha256':'e'*64}):
        with pytest.raises(ValueError):bridge._execution(replace(proof,**changed),expected)
    with pytest.raises(ValueError):bridge._execution(SimpleNamespace(**asdict(proof)),expected)


def test_source_imports_no_torch_and_default_cli_is_inert():
    import subprocess,sys
    code="import sys; import mnc_harness.adapters.patchcore_worker as w; assert 'torch' not in sys.modules; assert 'pydantic' not in sys.modules; assert 'mnc_harness.comparison' not in sys.modules; assert not w.readiness()['ready']"
    result=subprocess.run([sys.executable,'-I','-B','-c',"import sys;sys.path.insert(0,"+repr(str(PROJECT))+");"+code],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_actual_worker_metadata_writer_emits_finite_canonical_bytes(tmp_path):
    path=tmp_path/'bank-manifest.json';value={'raw_score':9.0,'confidence':None}
    actual=worker._write(path,value)
    assert actual==hashlib.sha256(path.read_bytes()).hexdigest() and json.loads(path.read_bytes())==value
    with pytest.raises(FileExistsError):worker._write(path,value)


def test_actual_metadata_preparation_writes_owned_plan_and_cannot_overwrite():
    import importlib.util,shutil
    tool=PROJECT/'tools/prepare-patchcore-source.py'
    spec=importlib.util.spec_from_file_location('patchcore_source_fixture',tool);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    output=PROJECT/'runtime/patchcore-development'/('pure-fixture-'+uuid4().hex)
    try:
        record=module.prepare(output)
        raw=Path(record['path']).read_bytes();assert hashlib.sha256(raw).hexdigest()==record['sha256']
        report=json.loads(raw)
        assert report['fit_samples']==499 and report['dev_samples']==175 and report['model_called'] is False
        assert report['runtime_registration'] is report['executor_registration'] is report['threshold_policy'] is None
        with pytest.raises(ValueError):module.prepare(output)
    finally:
        if output.resolve().is_relative_to((PROJECT/'runtime/patchcore-development').resolve()) and output.is_dir():shutil.rmtree(output)
