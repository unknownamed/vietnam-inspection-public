"""Only explicit synthetic providers; no model, training, network or lab work."""

from dataclasses import replace
import json
import sqlite3

import pytest

from mnc_harness.candidates import canonical, sha256
from mnc_harness.evaluation import ExpectedCounts
from mnc_harness.experiments import (ArtifactFile, BuildOutcome, EvaluationOutcome, ExperimentPipeline,
                                     FrozenEvaluationBinding, PhaseOutcome, TokenUsage, TrainingArtifact,
                                     TrainingOutcome)
from mnc_harness.research import CandidatePlan, ExecutionPaused, ProviderFailure, ResearchController
from test_candidates import synthetic_change, synthetic_proposal, synthetic_seed


def setup_pipeline(tmp_path, **overrides):
    seed = synthetic_seed(tmp_path)
    proposal = synthetic_proposal()
    binding = FrozenEvaluationBinding(
        data_fingerprint="d" * 64, evaluation_contract_fingerprint="e" * 64,
        expected_counts=ExpectedCounts(samples=2, positive=1, negative=1, groups=2, target_instances=1),
        sample_ids=("fake:positive", "fake:negative"), registration_ref="fake:registered-dev",
        training_data_ref="fake:registered-train", training_data_fingerprint="f" * 64)
    plan = CandidatePlan(name=proposal.name, hypothesis=proposal.hypothesis, evidence=proposal.evidence_ids,
                         new_inputs=proposal.new_input_ids,
                         method_fingerprint=sha256(canonical({"change_steps": list(proposal.method.change_steps),
                                                              "validation_steps": list(proposal.method.validation_steps)}).encode()),
                         implementation_fingerprint=seed.expected_fingerprint, data_fingerprint=binding.data_fingerprint,
                         evaluation_contract_fingerprint=binding.evaluation_contract_fingerprint,
                         proposal_id="a" * 64, consumed_tokens=97)
    calls = []

    def build(proposal, source):
        calls.append("build")
        return BuildOutcome(changes=(synthetic_change(source),),
                            usage=TokenUsage(input_tokens=11, output_tokens=7, cached_input_tokens=5,
                                             reasoning_output_tokens=3), cleanup_verified=True)

    def validate(snapshot, registered):
        calls.append("validation")
        return PhaseOutcome(usage=TokenUsage(input_tokens=0, output_tokens=0), cleanup_verified=True)

    def evaluate(snapshot, registered, artifact):
        calls.append("evaluation")
        return EvaluationOutcome(report=report(snapshot, registered, artifact),
                                 usage=TokenUsage(input_tokens=3, output_tokens=2), cleanup_verified=True)

    values = dict(seed=seed, binding=binding, proposal_resolver=lambda _: proposal, builder=build,
                  validator=validate, evaluator=evaluate, execution_enabled=True)
    values.update(overrides)
    return ExperimentPipeline(tmp_path / "runtime", **values), plan, calls


def report(snapshot, binding, artifact=None):
    return {"artifact_fingerprint": snapshot.fingerprint, "data_fingerprint": binding.data_fingerprint,
            "evaluation_contract_fingerprint": binding.evaluation_contract_fingerprint,
            "trained_artifact_fingerprint": artifact.fingerprint if artifact else None,
            "sample_ids": list(binding.sample_ids), "complete": True, "missing_sample_ids": [], "engine_errors": {},
            "counts": {"expected_samples": 2, "completed_samples": 2, "positive_images": 1, "negative_images": 1,
                       "physical_groups": 2, "ground_truth_instances": 1, "tp": 1, "fn": 0, "fp": 0, "tn": 1,
                       "matched_instances": 1, "predicted_boxes": 1},
            "metrics": {"image_recall": 1.0, "normal_image_fpr": 0.0, "image_precision": 1.0, "image_f1": 1.0,
                        "location_recall": 1.0, "box_precision": 1.0}}


def test_disabled_and_missing_providers_do_not_call_builder_or_create_files(tmp_path):
    subject, plan, calls = setup_pipeline(tmp_path, execution_enabled=False)
    assert subject.status()["job_count"] == 0
    with pytest.raises(ExecutionPaused):
        subject(plan)
    assert calls == [] and not subject.root.exists()
    subject.execution_enabled = True
    subject.evaluator = None
    with pytest.raises(ProviderFailure, match="experiment_provider_not_connected") as caught:
        subject(plan)
    assert caught.value.consumed_tokens == 0 and calls == [] and not subject.root.exists()


def test_full_dynamic_pipeline_keeps_fingerprints_counts_and_actual_usage(tmp_path):
    subject, plan, calls = setup_pipeline(tmp_path)
    outcome = subject(plan)
    assert calls == ["build", "validation", "evaluation"]
    assert outcome.status == "completed" and outcome.consumed_tokens == 23
    assert outcome.metrics == {"tp": 1, "fn": 0, "fp": 0, "tn": 1, "location_recall": 1, "location_precision": 1}
    assert subject.status()["reported_tokens"] == 23
    with sqlite3.connect(subject.ledger_path) as db:
        raw = json.loads(db.execute("SELECT result FROM jobs").fetchone()[0])
        usage = json.loads(db.execute("SELECT details FROM receipts WHERE phase='build'").fetchone()[0])["usage"]
    assert raw["report"]["data_fingerprint"] == plan.data_fingerprint
    assert len(raw["report"]["artifact_fingerprint"]) == 64
    assert usage["input_tokens"] == 11 and usage["output_tokens"] == 7
    # Planner usage is separately accounted by the controller, never added twice.
    assert outcome.consumed_tokens != 23 + plan.consumed_tokens
    with pytest.raises(ProviderFailure, match="duplicate_experiment_job"):
        subject(plan)
    assert calls == ["build", "validation", "evaluation"]


def test_training_checkpoint_is_pinned_and_supplied_to_frozen_evaluator(tmp_path):
    observed = []
    output = []

    def train(snapshot, binding, output_dir):
        assert binding.training_data_ref == "fake:registered-train"
        checkpoint = output_dir / "weights.bin"
        output.append(checkpoint)
        checkpoint.write_bytes(b"EXPLICIT SYNTHETIC CHECKPOINT; NO MODEL")
        pin = ArtifactFile(path=checkpoint, sha256=sha256(checkpoint.read_bytes()))
        artifact = TrainingArtifact(files=(pin,), fingerprint=sha256(canonical([pin.sha256]).encode()))
        return TrainingOutcome(artifact=artifact, usage=TokenUsage(input_tokens=2, output_tokens=4), cleanup_verified=True)

    def evaluate(snapshot, binding, artifact):
        observed.append(artifact)
        artifact.verify()
        return EvaluationOutcome(report=report(snapshot, binding, artifact),
                                 usage=TokenUsage(input_tokens=0, output_tokens=0), cleanup_verified=True)

    subject, plan, _ = setup_pipeline(tmp_path, trainer=train, evaluator=evaluate, training_required=True)
    result = subject(plan)
    assert result.consumed_tokens == 24 and observed[0].files[0].path == output[0]


@pytest.mark.parametrize("phase,cleanup,tokens", [("build", True, 8), ("validation", True, 9),
                                                ("evaluation", False, 4), ("validation", None, None)])
def test_failures_preserve_prior_plus_reported_cost_and_gate_later_calls(tmp_path, phase, cleanup, tokens):
    subject, plan, calls = setup_pipeline(tmp_path)

    def fail(*args):
        calls.append(phase + "_failure")
        raise ProviderFailure("fake_provider_failure", consumed_tokens=tokens, cleanup_verified=cleanup)

    setattr(subject, {"build": "builder", "validation": "validator", "evaluation": "evaluator"}[phase], fail)
    with pytest.raises(ProviderFailure, match="fake_provider_failure") as caught:
        subject(plan)
    prior = 0 if phase == "build" else 18
    assert caught.value.consumed_tokens == (prior + tokens if tokens is not None else None)
    assert caught.value.cleanup_verified is cleanup
    assert calls[-1] == phase + "_failure"
    assert subject.status()["reported_tokens"] == prior + (tokens or 0)
    assert subject.status()["reconciliation_required"] is (cleanup is not True or tokens is None)
    with pytest.raises(ProviderFailure, match="experiment_reconciliation_required" if cleanup is not True or tokens is None else "duplicate_experiment_job"):
        subject(plan)


@pytest.mark.parametrize("mutation,code", [
    (lambda value: value.update(data_fingerprint="0" * 64), "evaluation_binding_mismatch"),
    (lambda value: value.update(complete=False, missing_sample_ids=["fake:negative"]), "evaluation_incomplete"),
    (lambda value: value.update(sample_ids=["fake:positive", "fake:positive"]), "evaluation_incomplete"),
    (lambda value: value["counts"].update(completed_samples=1), "evaluation_incomplete"),
    (lambda value: value["counts"].update(tp=2), "evaluation_counts_invalid"),
    (lambda value: value["metrics"].update(image_recall=0.9), "evaluation_metrics_inconsistent"),
])
def test_partial_unbound_or_inconsistent_reports_never_become_performance_metrics(tmp_path, mutation, code):
    def evaluate(snapshot, binding, artifact):
        value = report(snapshot, binding, artifact)
        mutation(value)
        return EvaluationOutcome(report=value, usage=TokenUsage(input_tokens=5, output_tokens=6), cleanup_verified=True)

    subject, plan, _ = setup_pipeline(tmp_path, evaluator=evaluate)
    with pytest.raises(ProviderFailure, match=code) as caught:
        subject(plan)
    assert caught.value.consumed_tokens == 29
    with sqlite3.connect(subject.ledger_path) as db:
        row = db.execute("SELECT status,result FROM jobs").fetchone()
    assert row[0] == "failed" and json.loads(row[1])["metrics"] is None


def test_validation_is_not_performance_and_mutated_code_cannot_reach_evaluation(tmp_path):
    def mutate(snapshot, binding):
        (snapshot.workspace / "adapter.py").write_text("THRESHOLD = 100\n")
        return PhaseOutcome(usage=TokenUsage(input_tokens=1, output_tokens=2), cleanup_verified=True)

    subject, plan, calls = setup_pipeline(tmp_path, validator=mutate)
    with pytest.raises(ProviderFailure, match="candidate_artifact_changed") as caught:
        subject(plan)
    assert caught.value.consumed_tokens == 21 and calls == ["build"]


def test_pending_job_from_interruption_is_not_replayed(tmp_path):
    subject, plan, calls = setup_pipeline(tmp_path)
    with subject._db() as db:
        db.execute("INSERT INTO jobs(identity,binding,status,phase) VALUES ('interrupted','frozen','running','training_started')")
    with pytest.raises(ProviderFailure, match="experiment_reconciliation_required"):
        subject(plan)
    assert calls == [] and subject.status()["reconciliation_required"] is True


def test_returned_unknown_usage_or_cleanup_stops_before_validation(tmp_path):
    subject, plan, calls = setup_pipeline(tmp_path)
    subject.builder = lambda proposal, seed: BuildOutcome(changes=(synthetic_change(seed),), usage=None,
                                                         cleanup_verified=True)
    with pytest.raises(ProviderFailure, match="experiment_usage_unknown") as caught:
        subject(plan)
    assert caught.value.consumed_tokens is None and calls == []
    assert subject.status()["unknown_usage_records"] == 1
    assert subject.status()["reconciliation_required"] is True


def test_original_snapshot_is_rechecked_after_connected_providers(tmp_path):
    subject, plan, calls = setup_pipeline(tmp_path)

    def unsafe_fake(snapshot, binding):
        (subject.seed.root / "adapter.py").write_bytes(b"THRESHOLD = 777\n")
        return PhaseOutcome(usage=TokenUsage(input_tokens=0, output_tokens=0), cleanup_verified=True)

    subject.validator = unsafe_fake
    with pytest.raises(ProviderFailure, match="candidate_seed_changed"):
        subject(plan)
    assert calls == ["build"]


def test_trainer_cannot_bind_existing_external_model_as_owned_output(tmp_path):
    external = tmp_path / "protected-original-model.bin"
    external.write_bytes(b"synthetic original")
    prior = external.read_bytes()

    def unsafe_fake(snapshot, binding, output_dir):
        pin = ArtifactFile(path=external, sha256=sha256(prior))
        artifact = TrainingArtifact(files=(pin,), fingerprint=sha256(canonical([pin.sha256]).encode()))
        return TrainingOutcome(artifact=artifact, usage=TokenUsage(input_tokens=1, output_tokens=1), cleanup_verified=True)

    subject, plan, calls = setup_pipeline(tmp_path, trainer=unsafe_fake, training_required=True)
    with pytest.raises(ProviderFailure, match="training_artifact_location_invalid") as caught:
        subject(plan)
    assert caught.value.consumed_tokens == 20 and "evaluation" not in calls
    assert external.read_bytes() == prior


def test_routine_syntax_failure_reaches_next_plan_then_distinct_candidate_completes(tmp_path):
    subject, first, calls = setup_pipeline(tmp_path)
    first = replace(first, consumed_tokens=0)
    first_proposal = synthetic_proposal()
    second_proposal = synthetic_proposal("diagnosed second candidate")
    second_method = second_proposal.method.model_copy(update={"change_steps": ("Apply a different synthetic threshold",)})
    second_proposal = second_proposal.model_copy(update={"method": second_method})
    second = replace(first, name=second_proposal.name, proposal_id="b" * 64,
                     method_fingerprint=sha256(canonical({"change_steps": list(second_method.change_steps),
                                                          "validation_steps": list(second_method.validation_steps)}).encode()))
    subject.proposal_resolver = lambda plan: first_proposal if plan.proposal_id == first.proposal_id else second_proposal
    contexts = []

    def planner(context):
        contexts.append(context)
        return first if len(contexts) == 1 else second

    def builder(proposal, seed):
        source = "def broken(:" if proposal.name == first_proposal.name else "THRESHOLD = 3\n"
        return BuildOutcome(changes=(synthetic_change(seed, source),),
                            usage=TokenUsage(input_tokens=11, output_tokens=7), cleanup_verified=True)

    subject.builder = builder
    controller = ResearchController(tmp_path / "controller", execution_enabled=True, planner=planner, runner=subject)
    controller.control("start")
    failed = controller.cycle()
    assert failed["state"] == "idle" and failed["reason"] == "experiment_failed"
    completed = controller.cycle()
    assert completed["state"] == "idle" and completed["completed_count"] == 1
    assert completed["tokens_used"] == 41
    prior = contexts[1]["prior_experiments"][0]
    assert prior["status"] == "failed" and prior["outcome"]["failure_fingerprint"] == "candidate_static_validation_failed"
    assert prior["outcome"]["metrics"] is None
    with pytest.raises(ProviderFailure, match="duplicate_experiment_job"):
        subject(first)


@pytest.mark.parametrize("phase", ["validation", "training"])
def test_explicit_false_candidate_validation_or_training_is_routine_with_verified_cleanup(tmp_path, phase):
    subject, plan, calls = setup_pipeline(tmp_path, training_required=phase == "training")
    if phase == "validation":
        subject.validator = lambda *args: PhaseOutcome(passed=False, usage=TokenUsage(input_tokens=2, output_tokens=3), cleanup_verified=True)
    else:
        subject.trainer = lambda *args: TrainingOutcome(passed=False, usage=TokenUsage(input_tokens=2, output_tokens=3), cleanup_verified=True)
    result = subject(plan)
    assert result.status == "failed" and result.metrics is None and result.consumed_tokens == 23
    expected = "candidate_validation_failed" if phase == "validation" else "candidate_training_failed"
    assert result.failure_fingerprint == expected
    assert "evaluation" not in calls


@pytest.mark.parametrize("code,cleanup,usage,routine", [
    ("candidate_fit_failed", True, 7, True), ("candidate_interface_invalid", True, 7, True),
    ("worker_timeout", True, 7, True), ("candidate_security_violation", True, 7, False),
    ("candidate_static_validation_failed", True, 7, False),
    ("candidate_fit_failed", None, 7, False), ("candidate_fit_failed", True, None, False),
])
def test_only_clear_candidate_provider_errors_with_complete_usage_and_cleanup_are_routine(tmp_path, code, cleanup, usage, routine):
    def trainer(*args):
        raise ProviderFailure(code, consumed_tokens=usage, cleanup_verified=cleanup)

    subject, plan, calls = setup_pipeline(tmp_path, trainer=trainer, training_required=True)
    if routine:
        result = subject(plan)
        assert result.status == "failed" and result.failure_fingerprint == code and result.consumed_tokens == 25
    else:
        with pytest.raises(ProviderFailure, match=code):
            subject(plan)
    assert "evaluation" not in calls


def test_routine_failed_predictions_keep_full_cohort_but_never_metrics(tmp_path):
    class FailedPredictions(ProviderFailure):
        pass

    def evaluator(snapshot, binding, artifact):
        value = report(snapshot, binding, artifact)
        value.update(complete=False, metrics=None, engine_errors={binding.sample_ids[0]: "candidate_predict_failed"})
        value["counts"]["completed_samples"] = 1
        error = FailedPredictions("candidate_predict_failed", consumed_tokens=3, cleanup_verified=True)
        error.report = value
        raise error

    subject, plan, _ = setup_pipeline(tmp_path, evaluator=evaluator)
    result = subject(plan)
    assert result.status == "failed" and result.metrics is None and result.consumed_tokens == 21
    with sqlite3.connect(subject.ledger_path) as db:
        saved = json.loads(db.execute("SELECT result FROM jobs").fetchone()[0])
    assert saved["report"]["counts"]["expected_samples"] == 2
    assert saved["report"]["counts"]["completed_samples"] == 1
    assert saved["report"]["metrics"] is None


def test_runtime_fingerprint_is_part_of_job_binding_and_report_validation(tmp_path):
    subject, plan, _ = setup_pipeline(tmp_path)
    unbound = subject.binding
    subject.binding = replace(unbound, runtime_fingerprint="7" * 64)
    assert subject.binding.fingerprint != unbound.fingerprint
    with pytest.raises(ProviderFailure, match="evaluation_runtime_binding_mismatch"):
        subject(plan)


def test_routine_code_cannot_hide_invalid_failed_report_or_altered_original(tmp_path):
    subject, plan, _ = setup_pipeline(tmp_path)

    def invalid_report(snapshot, binding, artifact):
        error = ProviderFailure("candidate_predict_failed", consumed_tokens=3, cleanup_verified=True)
        error.report = report(snapshot, binding, artifact)  # A completed report cannot accompany failure.
        raise error

    subject.evaluator = invalid_report
    with pytest.raises(ProviderFailure, match="evaluation_failure_report_invalid"):
        subject(plan)

    other = tmp_path / "second-case"
    other.mkdir()
    subject, plan, _ = setup_pipeline(other, training_required=True)

    def alter_original(*args):
        (subject.seed.root / "adapter.py").write_bytes(b"x=999\n")
        raise ProviderFailure("candidate_fit_failed", consumed_tokens=3, cleanup_verified=True)

    subject.trainer = alter_original
    with pytest.raises(ProviderFailure, match="candidate_integrity_unverified"):
        subject(plan)
