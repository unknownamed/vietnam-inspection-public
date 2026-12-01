"""Explicit stdlib fixtures only. No AI, model, real training, GPU or lab use."""

from dataclasses import replace
import json
import os
from pathlib import Path
import sys

import pytest

from mnc_harness.candidate_runtime import (
    CandidateCpuRuntime, CandidateIsolationBoundary, EVALUATION_CONTRACT_FINGERPRINT,
    IsolatedWorkerOutcome, binding_from_development_manifest, score_development_predictions,
    inspect_runtime_implementation,
)
from mnc_harness.candidates import CandidateStore, SeedSnapshot, SourceChange, canonical, inspect_seed, sha256
from mnc_harness.development_data import DevelopmentDataPolicy, load_development_dataset
from mnc_harness.experiments import BuildOutcome, ExperimentPipeline, TokenUsage, _evaluation_metrics
from mnc_harness.research import CandidatePlan, ExecutionPaused, ProviderFailure
from test_candidates import synthetic_proposal
from test_development_data import registry


TEST_SOURCE = '''
from pathlib import Path
import json

def fit(samples, output_dir, config):
    assert len(samples) == 2
    assert all(set(sample) == {"sample_id", "image_ref", "image_sha256", "width", "height", "image_path", "is_defect", "boxes"} for sample in samples)
    checkpoint = output_dir / "checkpoint.json"
    checkpoint.write_text(json.dumps({"fixture": "explicit stdlib, no model", "train_samples": len(samples)}))
    return {"checkpoint": checkpoint.name}

def predict(image_path, artifact, config):
    assert len(image_path.stem) == 64 and image_path.suffix == ".image"
    if artifact is not None:
        checkpoint = json.loads(Path(artifact["checkpoint"]).read_bytes())
        assert checkpoint["train_samples"] == 2
    # Deliberate synthetic encoding from test_development_data; never a model.
    index = int(image_path.read_bytes().decode().rsplit(" ", 1)[1])
    defective = index % 2 == 1
    return {"image_defective": defective, "boxes": [{"x": .4, "y": .3, "width": .2, "height": .4}] if defective else []}
'''


class ExplicitStdlibTestBoundary:
    """Test-only delegator; makes no production/native-code isolation claim."""

    boundary = CandidateIsolationBoundary(mechanism="explicit_stdlib_test_boundary", evidence_ref="tests:explicit-stdlib-fixtures-only")
    configuration_fingerprint = sha256(b"Explicit stdlib test provider v1; not native isolation")

    def __init__(self):
        self.calls = []

    def execute(self, request, manifest, *, cpu_executor):
        assert manifest["isolation_scope"] == "explicit_stdlib_test_boundary"
        assert not manifest["readonly_assets"]
        assert cpu_executor.worker_module == "mnc_harness.candidate_worker"
        assert cpu_executor.max_cpu_threads == 4
        self.calls.append((request, manifest))
        result = cpu_executor(request, manifest)
        receipt = json.loads(cpu_executor.last_receipt_path.read_bytes())
        return IsolatedWorkerOutcome(result=result, cleanup_verified=receipt["cleanup_verified"], receipt_path=cpu_executor.last_receipt_path)


def snapshot(tmp_path, source=TEST_SOURCE):
    root = tmp_path / "seed"
    (root / "src").mkdir(parents=True)
    path = root / "src/algorithm.py"
    path.write_text("# Inert synthetic seed; no model.\n", encoding="utf-8")
    seed = SeedSnapshot(root=root, allowed_files=("src/algorithm.py",), expected_fingerprint=inspect_seed(root, ("src/algorithm.py",)))
    store = CandidateStore(tmp_path / "candidates")
    return store.materialize(seed, (SourceChange(path="src/algorithm.py", prior_sha256=sha256(path.read_bytes()), source=source),),
                             proposal_ref="a" * 64, proposal=synthetic_proposal())


def runtime(registry, tmp_path, **kwargs):
    policy = DevelopmentDataPolicy(allow_provisional_grouping=True)
    subject = CandidateCpuRuntime(registry, tmp_path / "cpu-runtime", policy=policy,
                                  execution_enabled=True, isolating_executor=kwargs.pop("isolating_executor", ExplicitStdlibTestBoundary()),
                                  implementation_pins=inspect_runtime_implementation(),
                                  timeout_seconds=kwargs.pop("timeout_seconds", 8), memory_limit_mb=256, **kwargs)
    binding = binding_from_development_manifest(registry, policy=policy, runtime_fingerprint=subject.fingerprint)
    return subject, binding


def assert_staging_removed(subject):
    staging = subject.runtime_root / "staging"
    assert not staging.exists() or list(staging.iterdir()) == []
    if subject.executor.last_receipt_path:
        receipt = json.loads(subject.executor.last_receipt_path.read_bytes())
        assert receipt["cleanup_verified"] is True and receipt["remaining_processes"] == 0
        assert receipt["payload_cleanup_verified"] is True
        assert list(subject.executor.last_receipt_path.parent.iterdir()) == [subject.executor.last_receipt_path]


def test_default_off_and_unisolated_native_runtime_are_inert(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Inert readiness touched files, launched or imported a candidate")

    subject = CandidateCpuRuntime(tmp_path / "missing-registry.json", tmp_path / "absent")
    monkeypatch.setattr("mnc_harness.candidate_runtime.load_development_dataset", forbidden)
    monkeypatch.setattr("mnc_harness.process_runner._WindowsJob", forbidden)
    assert subject.readiness() == {"ready": False, "execution_enabled": False, "isolation_connected": False,
                                   "ml_required": False, "ml_runtime_registered": False,
                                   "isolation_mechanism": None, "reason": "execution_paused"}
    with pytest.raises(ExecutionPaused):
        subject.trainer(None, None, tmp_path / "output")
    subject.execution_enabled = True
    assert subject.readiness()["reason"] == "isolation_missing"
    with pytest.raises(ProviderFailure, match="candidate_isolation_unregistered"):
        subject.evaluator(None, None, None)
    assert not subject.runtime_root.exists() and "torch" not in sys.modules


def test_binding_is_frozen_to_exact_dev_full_cohort_and_distinct_training_role(registry):
    policy = DevelopmentDataPolicy(allow_provisional_grouping=True)
    binding = binding_from_development_manifest(registry, policy=policy)
    assert binding.expected_counts.samples == 2 and binding.expected_counts.positive == 1
    assert binding.data_fingerprint != binding.training_data_fingerprint
    assert binding.evaluation_contract_fingerprint == EVALUATION_CONTRACT_FINGERPRINT
    assert binding.training_data_ref.endswith("#TRAIN")
    assert len(binding.sample_ids) == 2 and all(len(value) == 64 for value in binding.sample_ids)


@pytest.mark.skipif(os.name != "nt", reason="Private Windows Job required")
def test_explicit_fake_fit_and_predict_connect_pinned_artifact_without_dev_truth(registry, tmp_path):
    subject, binding = runtime(registry, tmp_path)
    candidate = snapshot(tmp_path)
    assert subject.validator(candidate, binding).passed
    output = tmp_path / "pipeline-training"
    output.mkdir()
    trained = subject.trainer(candidate, binding, output)
    assert trained.usage.total == 0 and trained.cleanup_verified is True
    trained.artifact.verify()
    assert {pin.path.name for pin in trained.artifact.files} == {"checkpoint.json", "output-manifest.json"}
    result = subject.evaluator(candidate, binding, trained.artifact)
    assert result.cleanup_verified is True and result.usage.total == 0
    # These numbers describe only deliberately encoded synthetic fixtures.
    assert _evaluation_metrics(result.report, candidate, binding, trained.artifact) == {
        "tp": 1, "fn": 0, "fp": 0, "tn": 1, "location_recall": 1, "location_precision": 1}
    assert result.report["qualified_for_final"] is False
    train_request = subject.isolating_executor.calls[0][0]
    dev_request = subject.isolating_executor.calls[1][0]
    assert "is_defect" in train_request["samples"][0]
    assert all(set(sample) == {"sample_id", "image_ref", "image_sha256", "width", "height", "image_path"}
               for sample in dev_request["samples"])
    assert "NOK" not in json.dumps(dev_request) and "native-label" not in json.dumps(dev_request)
    assert_staging_removed(subject)
    assert not list(candidate.workspace.rglob("__pycache__"))
    assert trained.artifact.files[0].path.is_file()  # CPU worker disposal cannot erase successful artifacts.


@pytest.mark.skipif(os.name != "nt", reason="Private Windows Job required")
@pytest.mark.parametrize("operation", [
    'open(config["outside"], "w").write("changed")',
    'open(config["outside"]).read()',
    '__import__("socket").socket()',
    '__import__("subprocess").Popen(["never-run"] )',
])
def test_python_authority_expansion_is_fatal_and_preserves_other_work(registry, tmp_path, operation):
    outside = tmp_path / "unrelated-private-source.txt"
    outside.write_text("unchanged sentinel", encoding="utf-8")
    source = 'def predict(image_path, artifact, config):\n    ' + operation + '\n    return {"image_defective": False, "boxes": []}\n'
    subject, binding = runtime(registry, tmp_path, config={"outside": str(outside)})
    candidate = snapshot(tmp_path, source)
    with pytest.raises(ProviderFailure, match="candidate_security_violation") as caught:
        subject.evaluator(candidate, binding, None)
    assert caught.value.cleanup_verified is True
    assert outside.read_text(encoding="utf-8") == "unchanged sentinel"
    assert_staging_removed(subject)


@pytest.mark.skipif(os.name != "nt", reason="Private Windows Job required")
def test_failed_fit_cleans_partial_output_and_worker_and_copied_inputs(registry, tmp_path):
    subject, binding = runtime(registry, tmp_path)
    candidate = snapshot(tmp_path, 'def fit(samples, output_dir, config):\n    (output_dir / "partial.bin").write_bytes(b"explicit fake partial")\n    raise RuntimeError("PRIVATE_SENTINEL")\n')
    output = tmp_path / "exclusive-output"
    output.mkdir()
    with pytest.raises(ProviderFailure) as caught:
        subject.trainer(candidate, binding, output)
    assert caught.value.cleanup_verified is True and caught.value.consumed_tokens == 0
    assert caught.value.code == "candidate_fit_failed"
    assert "PRIVATE_SENTINEL" not in str(caught.value)
    assert list(output.iterdir()) == []
    assert_staging_removed(subject)


def test_changed_binding_or_source_fails_before_candidate_execution(registry, tmp_path):
    subject, binding = runtime(registry, tmp_path)
    candidate = snapshot(tmp_path)
    changed_binding = replace(binding, data_fingerprint="a" * 64)
    with pytest.raises(ProviderFailure):
        subject.evaluator(candidate, changed_binding, None)
    assert subject.isolating_executor.calls == []
    (candidate.workspace / "src/algorithm.py").write_text("# changed", encoding="utf-8")
    with pytest.raises(ProviderFailure):
        subject.evaluator(candidate, binding, None)
    assert subject.isolating_executor.calls == [] and not subject.runtime_root.exists()


def test_parent_fixed_scoring_keeps_missing_errors_and_rejects_unknown_ids(registry, tmp_path):
    subject, binding = runtime(registry, tmp_path)
    candidate = snapshot(tmp_path)
    dataset = load_development_dataset(registry, policy=subject.policy)
    partial = {binding.sample_ids[0]: {"image_defective": False, "boxes": []}}
    report = score_development_predictions(dataset, candidate, binding, None, partial)
    assert report["metrics"] is None and report["missing_sample_ids"] == [binding.sample_ids[1]]
    assert report["counts"]["expected_samples"] == 2 and report["counts"]["completed_samples"] == 1
    partial[binding.sample_ids[1]] = {"error": "explicit_fake_error"}
    report = score_development_predictions(dataset, candidate, binding, None, partial)
    assert report["metrics"] is None and report["engine_errors"] == {binding.sample_ids[1]: "explicit_fake_error"}
    with pytest.raises(ValueError, match="membership"):
        score_development_predictions(dataset, candidate, binding, None, {"unknown": {"image_defective": False, "boxes": []}})
    with pytest.raises(ValueError, match="scoring_binding"):
        score_development_predictions(dataset, candidate, replace(binding, data_fingerprint="a" * 64), None, {})


def test_unknown_isolation_failure_cannot_claim_cleanup_or_keep_outputs(registry, tmp_path):
    class BrokenBoundary(ExplicitStdlibTestBoundary):
        def execute(self, request, manifest, *, cpu_executor):
            raise RuntimeError("Never convert unknown process ownership to success")

    subject, binding = runtime(registry, tmp_path, isolating_executor=BrokenBoundary())
    candidate = snapshot(tmp_path)
    with pytest.raises(ProviderFailure) as caught:
        subject.evaluator(candidate, binding, None)
    assert caught.value.cleanup_verified is None and caught.value.consumed_tokens == 0
    assert_staging_removed(subject)


def test_nonexclusive_training_output_is_preserved_and_never_passed_to_worker(registry, tmp_path):
    subject, binding = runtime(registry, tmp_path)
    candidate = snapshot(tmp_path)
    output = tmp_path / "other-outputs"
    output.mkdir()
    sentinel = output / "other-work.bin"
    sentinel.write_bytes(b"Must remain")
    with pytest.raises(ProviderFailure):
        subject.trainer(candidate, binding, output)
    assert sentinel.read_bytes() == b"Must remain" and subject.isolating_executor.calls == []


@pytest.mark.skipif(os.name != "nt", reason="Private Windows Job required")
def test_timeout_stops_only_owned_worker_and_cleans_stage(registry, tmp_path):
    subject, binding = runtime(registry, tmp_path, timeout_seconds=.5)
    candidate = snapshot(tmp_path, 'import time\ndef predict(image_path, artifact, config):\n    time.sleep(20)\n')
    with pytest.raises(ProviderFailure, match="worker_timeout") as caught:
        subject.evaluator(candidate, binding, None)
    assert caught.value.cleanup_verified is True
    assert_staging_removed(subject)


@pytest.mark.skipif(os.name != "nt", reason="Private Windows Job required")
def test_synthetic_pipeline_uses_exact_provider_contracts_and_preserves_artifact(registry, tmp_path):
    subject, binding = runtime(registry, tmp_path)
    # Constructing this fixture compiles text only; it never invokes a model.
    snapshot(tmp_path)
    root = tmp_path / "seed"
    seed = SeedSnapshot(root=root, allowed_files=("src/algorithm.py",), expected_fingerprint=inspect_seed(root, ("src/algorithm.py",)))
    proposal = synthetic_proposal()
    plan = CandidatePlan(
        name=proposal.name, hypothesis=proposal.hypothesis, evidence=proposal.evidence_ids,
        new_inputs=proposal.new_input_ids,
        method_fingerprint=sha256(canonical({"change_steps": list(proposal.method.change_steps),
                                             "validation_steps": list(proposal.method.validation_steps)}).encode()),
        implementation_fingerprint=seed.expected_fingerprint, data_fingerprint=binding.data_fingerprint,
        evaluation_contract_fingerprint=binding.evaluation_contract_fingerprint,
        proposal_id="b" * 64, consumed_tokens=0,
    )

    def builder(proposal, registered_seed):
        return BuildOutcome(changes=(SourceChange(path="src/algorithm.py",
                            prior_sha256=sha256((registered_seed.root / "src/algorithm.py").read_bytes()), source=TEST_SOURCE),),
                            usage=TokenUsage(input_tokens=0, output_tokens=0), cleanup_verified=True)

    pipeline = ExperimentPipeline(tmp_path / "pipeline-owned", seed=seed, binding=binding,
                                  proposal_resolver=lambda _: proposal, builder=builder,
                                  validator=subject.validator, trainer=subject.trainer, evaluator=subject.evaluator,
                                  training_required=True, execution_enabled=True)
    result = pipeline(plan)
    assert result.status == "completed" and result.cleanup_verified is True and result.consumed_tokens == 0
    assert result.metrics["tp"] == 1 and result.metrics["tn"] == 1
    artifacts = list((pipeline.root / "training").rglob("checkpoint.json"))
    assert len(artifacts) == 1 and artifacts[0].is_file()
    assert_staging_removed(subject)


@pytest.mark.skipif(os.name != "nt", reason="Private Windows Job required")
@pytest.mark.parametrize("body,code", [
    ('raise RuntimeError("PRIVATE_SENTINEL")', "candidate_predict_failed"),
    ('return {"score": .9}', "candidate_interface_invalid"),
])
def test_ordinary_candidate_errors_keep_incomplete_report_and_finite_code(registry, tmp_path, body, code):
    subject, binding = runtime(registry, tmp_path)
    candidate = snapshot(tmp_path, 'def predict(image_path, artifact, config):\n    ' + body + '\n')
    with pytest.raises(ProviderFailure, match=code) as caught:
        subject.evaluator(candidate, binding, None)
    failure = caught.value
    assert failure.cleanup_verified is True and failure.consumed_tokens == 0
    assert failure.report["complete"] is False and failure.report["metrics"] is None
    assert failure.report["counts"]["expected_samples"] == 2 and failure.report["counts"]["completed_samples"] == 0
    assert len(failure.report["engine_errors"]) == 2 and "PRIVATE_SENTINEL" not in json.dumps(failure.report)
    assert_staging_removed(subject)


@pytest.mark.skipif(os.name != "nt", reason="Private Windows Job required")
@pytest.mark.parametrize("outer_cleanup", [False, None])
def test_outer_cleanup_failure_cannot_be_replaced_by_cpu_receipt_success(registry, tmp_path, outer_cleanup):
    class IncompleteOuterBoundary(ExplicitStdlibTestBoundary):
        def execute(self, request, manifest, *, cpu_executor):
            outcome = super().execute(request, manifest, cpu_executor=cpu_executor)
            return replace(outcome, cleanup_verified=outer_cleanup)

    subject, binding = runtime(registry, tmp_path, isolating_executor=IncompleteOuterBoundary())
    candidate = snapshot(tmp_path)
    with pytest.raises(ProviderFailure, match="cleanup_unverified") as caught:
        subject.evaluator(candidate, binding, None)
    assert caught.value.cleanup_verified is outer_cleanup
    assert_staging_removed(subject)


@pytest.mark.skipif(os.name != "nt", reason="Private Windows Job required")
def test_receipt_of_another_request_cannot_prove_current_cleanup(registry, tmp_path):
    class WrongReceiptBoundary(ExplicitStdlibTestBoundary):
        def execute(self, request, manifest, *, cpu_executor):
            outcome = super().execute(request, manifest, cpu_executor=cpu_executor)
            receipt = json.loads(outcome.receipt_path.read_bytes())
            receipt["request_sha256"] = "a" * 64
            outcome.receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
            return outcome

    subject, binding = runtime(registry, tmp_path, isolating_executor=WrongReceiptBoundary())
    candidate = snapshot(tmp_path)
    with pytest.raises(ProviderFailure, match="cleanup_unverified") as caught:
        subject.evaluator(candidate, binding, None)
    assert caught.value.cleanup_verified is None
    assert_staging_removed(subject)


@pytest.mark.parametrize("change", ["config", "executor", "provider", "assets"])
def test_cached_runtime_identity_rejects_configuration_drift_before_execution(registry, tmp_path, change):
    subject, binding = runtime(registry, tmp_path)
    candidate = snapshot(tmp_path)
    fingerprint = subject.fingerprint
    if change == "config":
        subject._config_json = '{"changed":true}'
    elif change == "executor":
        subject.executor.memory_limit_mb += 1
    elif change == "provider":
        subject.isolating_executor.configuration_fingerprint = "f" * 64
    else:
        from mnc_harness.experiments import ArtifactFile
        subject.readonly_assets = (ArtifactFile(path=tmp_path / "never-open.bin", sha256="f" * 64),)
    assert subject.fingerprint == fingerprint and subject.readiness()["ready"] is False
    with pytest.raises(ProviderFailure):
        subject.evaluator(candidate, binding, None)
    assert subject.isolating_executor.calls == [] and not subject.runtime_root.exists()


@pytest.mark.parametrize("tokens", [17, None])
def test_boundary_failure_preserves_reported_or_unknown_usage(registry, tmp_path, tokens):
    class FailingBoundary(ExplicitStdlibTestBoundary):
        def execute(self, request, manifest, *, cpu_executor):
            raise ProviderFailure("explicit_boundary_failure", consumed_tokens=tokens, cleanup_verified=True)

    subject, binding = runtime(registry, tmp_path, isolating_executor=FailingBoundary())
    candidate = snapshot(tmp_path)
    with pytest.raises(ProviderFailure) as caught:
        subject.evaluator(candidate, binding, None)
    assert caught.value.consumed_tokens is tokens
    assert caught.value.cleanup_verified is None  # No current process evidence exists.
    assert_staging_removed(subject)


def test_server_implementation_change_is_not_a_routine_candidate_failure(registry, tmp_path, monkeypatch):
    subject, binding = runtime(registry, tmp_path)
    candidate = snapshot(tmp_path)
    from mnc_harness import candidate_runtime
    original_hash = candidate_runtime._hash_file
    monkeypatch.setattr(candidate_runtime, "_hash_file", lambda path: "f" * 64 if path.name == "evaluation.py" else original_hash(path))
    with pytest.raises(ProviderFailure, match="implementation_changed") as caught:
        subject.evaluator(candidate, binding, None)
    assert caught.value.cleanup_verified is True and subject.isolating_executor.calls == []


@pytest.mark.parametrize("tokens", [17, None])
def test_cleanup_failure_keeps_prior_boundary_usage(registry, tmp_path, monkeypatch, tokens):
    class FailingBoundary(ExplicitStdlibTestBoundary):
        def execute(self, request, manifest, *, cpu_executor):
            raise ProviderFailure("explicit_boundary_failure", consumed_tokens=tokens, cleanup_verified=True)

    subject, binding = runtime(registry, tmp_path, isolating_executor=FailingBoundary())
    candidate = snapshot(tmp_path)
    from mnc_harness import candidate_runtime
    original_cleanup = candidate_runtime._clean_owned_directory
    owned_stages = []

    def failed_cleanup(directory, parent, *, remove_root):
        owned_stages.append((directory, parent, remove_root))
        raise OSError("Explicit synthetic cleanup failure")

    monkeypatch.setattr(candidate_runtime, "_clean_owned_directory", failed_cleanup)
    with pytest.raises(ProviderFailure, match="staging_cleanup_unverified") as caught:
        subject.evaluator(candidate, binding, None)
    assert caught.value.consumed_tokens is tokens and caught.value.cleanup_verified is False
    # Clean only this test's captured exact owned UUID; no orphan fixture data.
    monkeypatch.setattr(candidate_runtime, "_clean_owned_directory", original_cleanup)
    for directory, parent, remove_root in owned_stages:
        original_cleanup(directory, parent, remove_root=remove_root)
    assert_staging_removed(subject)
