"""Diagnostic output stays bounded and cannot spill embedded receipts/secrets."""
import importlib.util
import json
from pathlib import Path

import pytest


@pytest.fixture
def viewer():
    path = Path(__file__).resolve().parent.parent / 'tools/summarize-lab-report.py'
    spec = importlib.util.spec_from_file_location('_lab_summary_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_embedded_payloads_and_unknown_diagnostics_never_leave_scalar_allowlist(viewer):
    private = 'EXPLICIT_TEST_PRIVATE_VALUE'
    report = {'state': 'not_verified', 'job_id': '00000000-0000-4000-8000-0bb5de138389',
        'raw_base64': private * 10000, 'spec': {'command': private},
        'post_exit_audit': {'receipt': {'arbitrary': private}, 'migration_helper_failure': {
            'value': {'error_code': 'checkpoint_migration_invalid', 'exception_type': 'ValueError',
                'source_function': 'execute_body', 'source_line': 17, 'message': private}}}}
    value = viewer.summary(report, 'a' * 64)
    raw = json.dumps(value)
    assert private not in raw and len(raw) <= 4096
    assert value['helper_failures']['migration_helper_failure']['source_line'] == 17
    assert value['summary_is_not_qualification'] is True


def test_read_is_qa_only_and_rejects_ambiguous_json(viewer, tmp_path):
    qa = tmp_path / 'qa-output'
    qa.mkdir()
    outside = tmp_path / 'private.json'
    outside.write_text('{"secret":"EXPLICIT_TEST_ONLY"}')
    with pytest.raises(ValueError, match='qa_json_required'):
        viewer.read_report(outside, qa=qa)
    path = qa / 'actual.json'
    path.write_text('{"state":"one","state":"two"}')
    with pytest.raises(ValueError, match='duplicate_json_key'):
        viewer.read_report(path, qa=qa)
    path.write_text('{"state":"known","raw_base64":"EXPLICIT_TEST_ONLY"}')
    report, sha = viewer.read_report(path, qa=qa)
    assert 'EXPLICIT_TEST_ONLY' not in json.dumps(viewer.summary(report, sha))


def test_missing_or_boolean_progress_is_not_zero_or_an_update(viewer):
    value = viewer.summary({'state': 'running', 'durable_checkpoint': {'updates': True,
        'committed_exposures': False, 'cursor': {'epoch': True, 'index': 0}}}, 'b' * 64)
    assert value['reported_progress'] is None and value['cleanup_verified'] is None
    value = viewer.summary({'state': 'paused', 'durable_checkpoint': {'updates': 63,
        'committed_exposures': 998, 'cursor': {'epoch': 1, 'index': 0}}}, 'b' * 64)
    assert value['reported_progress']['updates'] == 63


def test_patchcore_four_views_do_not_emit_raw_results_or_create_missing_counts(viewer):
    private='EXPLICIT_TEST_PRIVATE_VALUE'
    view={'complete':True,'counts':{'tp':34,'fn':1,'fp':2,'tn':120,'matched_instances':True,
        'predicted_boxes':-1,'positive_images':35,'negative_images':122,'raw_base64':private}}
    metrics={'native_policy':view,'common_clean_dev':{'native_policy':view,'common_top5':view},
        'common_top5':{'full175':view},'raw_predictions':private}
    report={'state':'exposed_development_evaluated','metrics':{'value':metrics},
        'result':{'value':{'raw_base64':private,'peak_allocated_bytes':100,'peak_reserved_bytes':200}}}
    value=viewer.summary(report,'a'*64)
    assert len(value['reported_development_views'])==4
    assert value['reported_development_views']['clean_native']['counts']['matched_instances'] is None
    assert value['reported_development_views']['clean_native']['counts']['predicted_boxes'] is None
    assert value['summary_is_not_qualification'] is True
    assert private not in json.dumps(value) and len(json.dumps(value))<4096


def test_saved_sidecar_and_actual_runtime_failure_remain_observations(viewer):
    value=viewer.summary({'state':'training_chunk_stopped_and_cleanup_verified','post_exit_audit':{
        'checkpoint_receipt':{'value':{'updates':378,'committed_exposures':5988,'cursor':{'epoch':6,'index':0}}},
        'guardian_runtime_postexit':{'state':'training_runtime_postexit_unverified','failure_code':'ValueError',
            'monitor_checks':1,'observed_max_monitor_gap_seconds':.6937389048}}},'a'*64)
    assert value['reported_progress']['updates']==378
    assert value['reported_runtime_postexit']['max_monitor_gap_seconds']==.6937389048
    assert value['summary_is_not_qualification'] is True
    assert 'performance_targets_achieved' not in value
