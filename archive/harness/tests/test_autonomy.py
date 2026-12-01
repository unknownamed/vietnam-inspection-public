"""Synthetic source/transport/phase fixtures only; no AI, model or candidate imports."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sqlite3

import pytest

from mnc_harness.autonomy import create_autonomous_development
from mnc_harness.candidate_runtime import CandidateCpuRuntime
from mnc_harness.candidates import CandidateStore, SeedSnapshot, canonical, inspect_seed, sha256
from mnc_harness.evaluation import ExpectedCounts
from mnc_harness.experiments import (
    ArtifactFile, EvaluationOutcome, FrozenEvaluationBinding, PhaseOutcome,
    TokenUsage, TrainingArtifact, TrainingOutcome,
)
from mnc_harness.model_port import ExecutionPolicy
from mnc_harness.planning import PlanningReference, PlanningScope
from mnc_harness.research import ExecutionPaused


ZERO_USAGE = TokenUsage(input_tokens=0, output_tokens=0)
NEVER_IMPORT = 'raise RuntimeError("synthetic candidate must never be imported")\n'


def source_payload(request):
    return json.loads(request["prompt"].split("SOURCE_DATA_BEGIN\n", 1)[1].split("\nSOURCE_DATA_END", 1)[0])


class ExplicitFakeTransport:
    fingerprint = sha256(b"explicit fake planning and coding transport")

    def __init__(self):
        self.calls = []
        self.planning_contexts = []
        self.sequence = []

    def __call__(self, request):
        self.calls.append(deepcopy(request))
        payload = source_payload(request)
        coding = "changes" in request["schema"]["properties"]
        if coding:
            self.sequence.append("coding")
            iteration = len(self.planning_contexts) + 1
            source = payload["sources"]["src/algorithm.py"]
            proposal = {"changes": [{"path": "src/algorithm.py", "prior_sha256": source["sha256"],
                                      "source": NEVER_IMPORT + f"THRESHOLD = {iteration}\n"}]}
            usage = {"input_tokens": 11, "output_tokens": 7,
                     "cached_input_tokens": 5, "reasoning_output_tokens": 3}
        else:
            self.sequence.append("planning")
            self.planning_contexts.append(payload["controller_summary"])
            iteration = len(self.planning_contexts)
            proposal = {
                "name": f"synthetic candidate {iteration}",
                "hypothesis": "Only explicit fake outcomes test the connected cycle.",
                "evidence_ids": ["fake:evidence"], "new_input_ids": ["fake:dev"],
                "method": {"description": "Synthetic source comparison",
                           "change_steps": [f"Set synthetic threshold to {iteration + 1}"],
                           "validation_steps": ["Check the registered full synthetic DEV cohort"],
                           "expected_outcome": "Unmeasured until the fake evaluator returns"},
            }
            usage = {"input_tokens": 100, "output_tokens": 30,
                     "cached_input_tokens": 70, "reasoning_output_tokens": 20}
        return {"schema_version": 1, "ok": True, "proposal": proposal, "usage": usage,
                "cleanup_verified": True, "error_code": None, "receipt_path": None}


class ExplicitFakeCandidateRuntime:
    """Phase providers do not execute the deliberately nonimportable candidate."""

    def __init__(self, *, execution_enabled=False, sequence=None):
        self.execution_enabled = execution_enabled
        self.sequence = sequence if sequence is not None else []
        self.snapshots = []
        self.artifacts = []
        self.reports = []

    def readiness(self):
        return {"ready": self.execution_enabled, "reason": "ready" if self.execution_enabled else "execution_paused"}

    def validator(self, snapshot, binding):
        self.sequence.append("validation")
        assert self.execution_enabled
        CandidateStore(snapshot.manifest_path.parent.parent).verify(snapshot)
        assert (snapshot.workspace / "src/algorithm.py").read_text().startswith(NEVER_IMPORT)
        assert not list(snapshot.workspace.rglob("__pycache__"))
        self.snapshots.append(snapshot)
        return PhaseOutcome(usage=ZERO_USAGE, cleanup_verified=True)

    def trainer(self, snapshot, binding, output_dir):
        self.sequence.append("TRAIN")
        assert binding.training_data_ref == "fake:TRAIN"
        assert binding.training_data_fingerprint == sha256(b"registered synthetic TRAIN")
        output = output_dir / "synthetic-artifact.json"
        output.write_text(canonical({"kind": "explicit_fake_no_training", "candidate": snapshot.fingerprint}), encoding="utf-8")
        pin = ArtifactFile(path=output, sha256=sha256(output.read_bytes()))
        artifact = TrainingArtifact(files=(pin,), fingerprint=sha256(canonical([pin.sha256]).encode()))
        self.artifacts.append(artifact)
        return TrainingOutcome(artifact=artifact, usage=ZERO_USAGE, cleanup_verified=True)

    def evaluator(self, snapshot, binding, artifact):
        self.sequence.append("DEV")
        artifact.verify()
        assert artifact is self.artifacts[-1]
        assert json.loads(artifact.files[0].path.read_text())["candidate"] == snapshot.fingerprint
        first = len(self.reports) == 0
        report = {
            "artifact_fingerprint": snapshot.fingerprint,
            "trained_artifact_fingerprint": artifact.fingerprint,
            "data_fingerprint": binding.data_fingerprint,
            "evaluation_contract_fingerprint": binding.evaluation_contract_fingerprint,
            "runtime_fingerprint": binding.runtime_fingerprint,
            "sample_ids": list(binding.sample_ids), "complete": True,
            "missing_sample_ids": [], "engine_errors": {},
            "counts": {"expected_samples": 4, "completed_samples": 4, "positive_images": 2,
                       "negative_images": 2, "physical_groups": 4, "ground_truth_instances": 2,
                       "tp": 1 if first else 2, "fn": 1 if first else 0,
                       "fp": 1 if first else 0, "tn": 1 if first else 2,
                       "matched_instances": 1 if first else 2, "predicted_boxes": 2},
            "metrics": {"image_recall": .5 if first else 1., "normal_image_fpr": .5 if first else 0.,
                        "image_precision": .5 if first else 1., "image_f1": .5 if first else 1.,
                        "location_recall": .5 if first else 1., "box_precision": .5 if first else 1.},
        }
        self.reports.append(report)
        return EvaluationOutcome(report=report, usage=ZERO_USAGE, cleanup_verified=True)


def registrations(tmp_path):
    seed_root = tmp_path / "registered-readonly-seed"
    (seed_root / "src").mkdir(parents=True)
    (seed_root / "src/algorithm.py").write_text(NEVER_IMPORT + "THRESHOLD = 1\n", encoding="utf-8")
    files = ("src/algorithm.py",)
    seed = SeedSnapshot(root=seed_root, allowed_files=files, expected_fingerprint=inspect_seed(seed_root, files))
    binding = FrozenEvaluationBinding(
        data_fingerprint=sha256(b"registered synthetic DEV"),
        evaluation_contract_fingerprint=sha256(b"frozen synthetic scoring contract"),
        expected_counts=ExpectedCounts(samples=4, positive=2, negative=2, groups=4, target_instances=2),
        sample_ids=tuple(f"fake:DEV-{index}" for index in range(4)), registration_ref="fake:exposed-DEV",
        training_data_ref="fake:TRAIN", training_data_fingerprint=sha256(b"registered synthetic TRAIN"),
    )
    transport = ExplicitFakeTransport()
    scope = PlanningScope(
        data_fingerprint=binding.data_fingerprint,
        evaluation_contract_fingerprint=binding.evaluation_contract_fingerprint,
        implementation_fingerprint=seed.expected_fingerprint, transport_fingerprint=transport.fingerprint,
        evidence=(PlanningReference(id="fake:evidence", summary="Explicit synthetic prior evidence"),),
        new_inputs=(PlanningReference(id="fake:dev", summary="Registered synthetic DEV cohort"),),
    )
    return dict(scope=scope, seed=seed, binding=binding, transport=transport)


def test_default_assembly_and_readiness_do_not_start_any_execution(tmp_path, monkeypatch):
    registered = registrations(tmp_path)
    runtime = ExplicitFakeCandidateRuntime()
    assembled = create_autonomous_development(tmp_path / "autonomy", candidate_runtime=runtime, **registered)
    assert assembled.controller.status()["state"] == "paused"
    assert runtime.execution_enabled is False
    assert registered["transport"].calls == []
    assert runtime.sequence == []
    # The existing controller constructor opens only its durable idle ledger.
    assert (assembled.root / "controller/research.sqlite3").is_file()
    assert not assembled.builder.root.exists()
    assert not assembled.planner.root.exists()
    assert not assembled.pipeline.root.exists()

    def forbidden(*_args, **_kwargs):
        pytest.fail("readiness may not access files, SQLite or start execution")

    with monkeypatch.context() as patched:
        for name in ("open", "read_bytes", "read_text", "is_file", "is_dir", "exists", "mkdir", "stat"):
            patched.setattr(Path, name, forbidden)
        patched.setattr(sqlite3, "connect", forbidden)
        ready = assembled.readiness()
        assert ready["ready"] is False and ready["reason"] == "execution_paused"
    with pytest.raises(ExecutionPaused):
        assembled.loop.run(max_cycles=1)
    assert registered["transport"].calls == [] and runtime.sequence == []


def test_two_complete_cycles_keep_source_artifacts_full_dev_and_all_actual_costs(tmp_path):
    registered = registrations(tmp_path)
    transport = registered["transport"]
    runtime = ExplicitFakeCandidateRuntime(execution_enabled=True, sequence=transport.sequence)
    kwargs = dict(candidate_runtime=runtime, execution_policy=ExecutionPolicy(research_enabled=True), **registered)
    seed_before = (registered["seed"].root / "src/algorithm.py").read_bytes()
    assembled = create_autonomous_development(tmp_path / "autonomy", **kwargs)
    assert assembled.readiness()["ready"] is True
    assert transport.calls == []
    result = assembled.loop.run(max_cycles=2)
    assert result["cycles"] == 2 and result["reason"] == "cycle_bound_reached"
    assert result["status"]["completed_count"] == 2
    assert result["status"]["tokens_used"] == 2 * (130 + 18)
    assert transport.sequence == ["planning", "coding", "validation", "TRAIN", "DEV"] * 2
    assert assembled.planner.status()["reported_tokens"] == 260
    assert assembled.builder.status()["reported_tokens"] == 36
    assert assembled.pipeline.status()["reported_tokens"] == 36
    assert transport.planning_contexts[0]["prior_experiments"] == []
    second = transport.planning_contexts[1]
    assert second["completed_count"] == 1 and second["tokens_used"] == 148
    assert second["prior_experiments"][0]["status"] == "completed"
    assert second["prior_experiments"][0]["consumed_tokens"] == 18
    assert second["prior_experiments"][0]["metrics"]["recall"] == .5
    assert second["prior_experiments"][0]["cleanup_verified"] is True
    assert len({snapshot.fingerprint for snapshot in runtime.snapshots}) == 2
    assert len({artifact.fingerprint for artifact in runtime.artifacts}) == 2
    for index, (snapshot, artifact, report) in enumerate(zip(runtime.snapshots, runtime.artifacts, runtime.reports), 2):
        assert (snapshot.workspace / "src/algorithm.py").read_text() == NEVER_IMPORT + f"THRESHOLD = {index}\n"
        assert snapshot.baseline_fingerprint == registered["seed"].expected_fingerprint
        assert set(report["sample_ids"]) == set(registered["binding"].sample_ids)
        assert report["counts"]["completed_samples"] == 4
        assert report["trained_artifact_fingerprint"] == artifact.fingerprint
        artifact.verify()
    assert (registered["seed"].root / "src/algorithm.py").read_bytes() == seed_before
    with sqlite3.connect(assembled.pipeline.ledger_path) as connection:
        jobs = [json.loads(row[0]) for row in connection.execute("SELECT result FROM jobs ORDER BY rowid")]
    assert [job["report"] for job in jobs] == runtime.reports
    reopened = create_autonomous_development(tmp_path / "autonomy", **kwargs)
    assert reopened.controller.status()["tokens_used"] == 296
    assert reopened.controller.status()["completed_count"] == 2
    assert len(transport.calls) == 4  # Reassembly never starts a third cycle.


def test_missing_real_candidate_isolation_blocks_before_paid_planning(tmp_path):
    registered = registrations(tmp_path)
    # No manifest is read: missing external isolation is found before any cycle.
    runtime = CandidateCpuRuntime(tmp_path / "unread-manifest.json", tmp_path / "cpu-runtime", execution_enabled=True)
    assembled = create_autonomous_development(
        tmp_path / "autonomy", candidate_runtime=runtime,
        execution_policy=ExecutionPolicy(research_enabled=True), **registered,
    )
    ready = assembled.readiness()
    assert ready["ready"] is False
    assert assembled.binding.runtime_fingerprint == runtime.fingerprint
    assert registered["binding"].runtime_fingerprint is None
    assert {"validator", "trainer", "evaluator"} <= set(ready["pipeline"]["missing"])
    result = assembled.loop.run(max_cycles=1)
    assert result["status"]["reason"] == "runner_not_ready"
    assert result["status"]["tokens_used"] == 0
    assert registered["transport"].calls == []
    assert not runtime.runtime_root.exists()


def test_runtime_configuration_is_bound_without_rewriting_an_existing_pin(tmp_path):
    registered = registrations(tmp_path)
    runtime = ExplicitFakeCandidateRuntime(execution_enabled=True)
    runtime.fingerprint = sha256(b"explicit fake runtime configuration")
    policy = ExecutionPolicy(research_enabled=True)
    assembled = create_autonomous_development(tmp_path / "autonomy", candidate_runtime=runtime,
                                               execution_policy=policy, **registered)
    assert assembled.binding.runtime_fingerprint == runtime.fingerprint
    result = assembled.loop.run(max_cycles=1)
    assert result["status"]["completed_count"] == 1
    assert runtime.reports[0]["runtime_fingerprint"] == runtime.fingerprint
    wrong = {**registered, "binding": replace(registered["binding"], runtime_fingerprint="0" * 64)}
    with pytest.raises(ValueError, match="autonomy_runtime_binding_mismatch"):
        create_autonomous_development(tmp_path / "mismatch", candidate_runtime=runtime,
                                      execution_policy=policy, **wrong)
    assert not (tmp_path / "mismatch").exists()


@pytest.mark.parametrize("change,code", [
    ("data", "autonomy_scope_binding_mismatch"),
    ("evaluation", "autonomy_scope_binding_mismatch"),
    ("implementation", "autonomy_scope_seed_mismatch"),
    ("transport", "autonomy_transport_scope_mismatch"),
    ("seed", "candidate_seed_changed"),
])
def test_scope_and_registered_seed_must_match_before_any_ledger_or_call(tmp_path, change, code):
    registered = registrations(tmp_path)
    if change == "seed":
        (registered["seed"].root / "src/algorithm.py").write_text("CHANGED = True\n")
    else:
        key = {"data": "data_fingerprint", "evaluation": "evaluation_contract_fingerprint",
               "implementation": "implementation_fingerprint", "transport": "transport_fingerprint"}[change]
        registered["scope"] = registered["scope"].model_copy(update={key: "0" * 64})
    root = tmp_path / "autonomy"
    with pytest.raises(ValueError, match=code):
        create_autonomous_development(root, candidate_runtime=ExplicitFakeCandidateRuntime(), **registered)
    assert not root.exists() and registered["transport"].calls == []


@pytest.mark.parametrize("research,runtime_enabled", [(False, True), (True, False)])
def test_factory_never_changes_candidate_runtime_authorization(tmp_path, research, runtime_enabled):
    registered = registrations(tmp_path)
    runtime = ExplicitFakeCandidateRuntime(execution_enabled=runtime_enabled)
    with pytest.raises(ValueError, match="autonomy_execution_policy_mismatch"):
        create_autonomous_development(
            tmp_path / "autonomy", candidate_runtime=runtime,
            execution_policy=ExecutionPolicy(research_enabled=research), **registered,
        )
    assert runtime.execution_enabled is runtime_enabled
    assert not (tmp_path / "autonomy").exists() and registered["transport"].calls == []


def test_lab_policy_and_seed_output_overlap_are_rejected(tmp_path):
    registered = registrations(tmp_path)
    runtime = ExplicitFakeCandidateRuntime()
    with pytest.raises(ValueError, match="lab_executor_not_connected"):
        create_autonomous_development(tmp_path / "autonomy", candidate_runtime=runtime,
                                      execution_policy=ExecutionPolicy(lab_enabled=True), **registered)
    with pytest.raises(ValueError, match="autonomy_seed_runtime_overlap"):
        create_autonomous_development(registered["seed"].root / "runtime", candidate_runtime=runtime, **registered)
    assert registered["transport"].calls == []


def test_training_binding_and_resource_guard_preflight_prevent_paid_calls(tmp_path):
    registered = registrations(tmp_path)
    runtime = ExplicitFakeCandidateRuntime(execution_enabled=True)
    policy = ExecutionPolicy(research_enabled=True)
    no_train = {**registered, "binding": replace(registered["binding"], training_data_ref=None, training_data_fingerprint=None)}
    incomplete = create_autonomous_development(tmp_path / "no-training", candidate_runtime=runtime,
                                               execution_policy=policy, **no_train)
    assert "training_data_binding" in incomplete.readiness()["pipeline"]["missing"]
    assert incomplete.loop.run(max_cycles=1)["status"]["reason"] == "runner_not_ready"
    guarded = create_autonomous_development(tmp_path / "guarded", candidate_runtime=runtime,
                                            execution_policy=policy, resource_guard=lambda: False, **registered)
    assert guarded.loop.run(max_cycles=2)["reason"] == "resource_unavailable"
    assert registered["transport"].calls == [] and runtime.sequence == []
