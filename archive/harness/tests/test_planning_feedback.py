"""A next plan must see the previous method, without replaying entire logs."""

import json

from mnc_harness.planning import _context_summary
from mnc_harness.research import ExperimentResult
from mnc_harness.research_runtime import create_research_runtime
from mnc_harness.model_port import ExecutionPolicy
from test_research_runtime import ExplicitPlanningTransport, assembled_scope


def test_next_request_contains_actual_registered_method_and_result(tmp_path):
    transport = ExplicitPlanningTransport()
    runtime = create_research_runtime(tmp_path, scope=assembled_scope(), transport=transport,
                                      experiment_runner=lambda _: ExperimentResult(status="failed", consumed_tokens=0,
                                        cleanup_verified=True, failure_fingerprint="candidate_static_validation_failed"),
                                      execution_policy=ExecutionPolicy(research_enabled=True))
    outcome = runtime.loop.run(max_cycles=2)
    assert outcome["cycles"] == 2 and len(transport.calls) == 2
    prompt = transport.calls[1]["prompt"]
    assert "합성 후보 1를 등록한다." in prompt
    assert "candidate_static_validation_failed" in prompt
    assert "모의 실패의 개선을 비교한다." in prompt
    assert "runtime" not in prompt.lower()  # No working directory or raw history.
    assert outcome["status"]["tokens_used"] == 240


def test_method_summary_has_explicit_omissions_and_numeric_bounds():
    context = {"prior_experiments": [{"identity": "a" * 64, "registered_plan": {
        "name": "Synthetic", "hypothesis": "H" * 1000, "private_log": "NEVER_FORWARD_THIS",
        "method": {"description": "D" * 900, "change_steps": ["C" * 700] * 30,
                   "validation_steps": ["check"], "raw_chat": "NEVER_FORWARD_THIS"}}}],
        "raw_chat": "NEVER_FORWARD_THIS"}
    summary = _context_summary(context)
    registered = summary["prior_experiments"][0]["registered_plan"]
    assert registered["summary_truncated"] is True
    assert len(registered["hypothesis"]) == 600
    method = registered["method"]
    assert len(method["description"]) == 600
    assert len(method["change_steps"]) == 8 and len(method["change_steps"][0]) == 300
    assert method["change_steps_total"] == 30
    assert "NEVER_FORWARD_THIS" not in json.dumps(summary)


def test_corrupt_registered_archive_blocks_without_another_paid_request(tmp_path):
    import sqlite3

    transport = ExplicitPlanningTransport()
    runtime = create_research_runtime(tmp_path, scope=assembled_scope(), transport=transport,
                                      experiment_runner=lambda _: ExperimentResult(status="completed", consumed_tokens=0,
                                        cleanup_verified=True, metrics={"tp": 1, "fn": 0, "fp": 0, "tn": 1}),
                                      execution_policy=ExecutionPolicy(research_enabled=True))
    runtime.loop.run(max_cycles=1)
    with sqlite3.connect(runtime.controller.planner.ledger_path) as db:
        db.execute("UPDATE planning_requests SET proposal_json='{}'")
    outcome = runtime.loop.run(max_cycles=1)
    assert len(transport.calls) == 1 and outcome["status"]["tokens_used"] == 120
    event = outcome["status"]["events"][-1]
    assert event["details"]["provider_code"] == "planning_archive_unverifiable"
    assert event["details"]["cleanup_verified"] is True
    with sqlite3.connect(runtime.controller.path) as db:
        assert db.execute("SELECT consumed_tokens FROM usage_ledger ORDER BY id DESC LIMIT 1").fetchone()[0] == 0

