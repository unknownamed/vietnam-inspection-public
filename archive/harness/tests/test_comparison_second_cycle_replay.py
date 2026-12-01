"""Retained metadata/source arithmetic only; no candidate import or execution."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import pytest

ROOT=Path(__file__).parents[1]


def module():
    spec=importlib.util.spec_from_file_location('_second_cycle_replay_test',ROOT/'tools/verify-comparison-real-second-cycle.py')
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


@pytest.fixture
def evidence():
    m=module();old=m.legacy();registration=json.loads(old.CONFIG.read_bytes())
    dataset=old.load_development_dataset(ROOT/registration['dataset']['path'],policy=old.DevelopmentDataPolicy(allow_provisional_grouping=True))
    workspace=old.ROOT/'experiments/candidates/0633c0491ee39362cfa8d91334520254ec807067ac4b05392fa7e4c04c8534ac/workspace'
    metadata=json.loads((old.ROOT/'experiments/training/a491ff13826771e960a2adef3001b756cd4bd0ed728307285db3778fdaec649f/postprocess.json').read_bytes())
    return m,metadata,dataset,SimpleNamespace(workspace=workspace)


def test_actual_metadata_distinguishes_inventory_from_positive_fit_and_all_steps(evidence):
    m,metadata,dataset,snapshot=evidence;summary=m.training_summary(metadata,dataset,snapshot)
    assert summary['metadata_reported_optimizer_updates_total']==1471
    assert summary['search_updates']==1047 and summary['selected_final_head_updates']==424
    assert summary['original_TRAIN_positive_inventory']==43 and summary['original_positive_grids_used_for_fit_or_selection']==0
    assert summary['optimizer_tensors_deserialized'] is False and summary['independent_live_optimizer_step_counter_observed'] is False
    assert summary['normal_threshold_subset_is_independent_calibration'] is False


@pytest.mark.parametrize('mutation',[
    lambda v:v.update(updates=424),lambda v:v.update(final_model_updates=1471),
    lambda v:v.update(original_defect_examples_used_for_fit_or_selection=43),
    lambda v:v.update(original_defect_examples_used_for_fit_or_selection=False),
    lambda v:v.update(DEV_used_in_fit=True),lambda v:v.update(actual_backbone_forward_performed=True),
    lambda v:v['search_history'][0]['training'].update(updates=True),
    lambda v:v['final_fit_history'][0].update(mean_loss=float('nan')),
    lambda v:v['training_lineage']['final_fit'][0].update(sample_id=v['training_lineage']['excluded_original_defect_TRAIN_ids'][0]),
    lambda v:v['training_lineage']['normal_threshold_calibration'].pop(),
])
def test_changed_update_positive_or_role_declarations_rejected(evidence,mutation):
    m,original,dataset,snapshot=evidence;value=deepcopy(original);mutation(value)
    with pytest.raises(ValueError,match='training_provenance_changed'):m.training_summary(value,dataset,snapshot)


def test_default_replay_inert_and_first_source_and_proof_pins(capsys):
    m=module();assert m.main([])==0
    assert 'not_verified' in capsys.readouterr().out
    assert m.hashlib.sha256(m.FIRST_HELPER.read_bytes()).hexdigest()==m.FIRST_HELPER_SHA
    assert m.hashlib.sha256(m.FIRST_PROOF.read_bytes()).hexdigest()==m.FIRST_PROOF_SHA
