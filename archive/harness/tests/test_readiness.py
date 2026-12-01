"""Provider preflight must prevent wasted planning, without executing candidates."""

import pytest

from mnc_harness.research import ResearchController
from mnc_harness.research_runtime import ResearchLoop


class UnavailableRunner:
    def __init__(self, response=None):
        self.response = response
        self.executed = False

    def readiness(self):
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def __call__(self, _):
        self.executed = True
        pytest.fail("Unavailable experiment provider was invoked")


@pytest.mark.parametrize("response", [None, {}, {"ready": False}, {"ready": 1}, ValueError("preflight")])
def test_unavailable_provider_stops_before_planning_or_cost(tmp_path, response):
    calls = []
    runner = UnavailableRunner(response)
    controller = ResearchController(tmp_path, execution_enabled=True,
                                    planner=lambda _: calls.append("paid planning"), runner=runner)
    result = ResearchLoop(controller, execution_enabled=True).run(max_cycles=2)
    assert result["reason"] == "runner_not_ready"
    assert result["status"]["tokens_used"] == 0
    assert result["status"]["experiment_count"] == 0
    assert calls == [] and not runner.executed


def test_start_rechecks_provider_conditions_after_configuration_repair(tmp_path):
    runner = UnavailableRunner({"ready": False})
    controller = ResearchController(tmp_path, execution_enabled=True, planner=lambda _: None, runner=runner)
    assert controller.control("start")["reason"] == "runner_not_ready"
    runner.response = {"ready": True}
    assert controller.control("start")["state"] == "idle"
    assert not runner.executed


def test_pipeline_rejects_nested_bound_provider_before_creating_ledger(tmp_path):
    from mnc_harness.candidates import SeedSnapshot
    from mnc_harness.experiments import ExperimentPipeline, ExpectedCounts, FrozenEvaluationBinding

    class NativeRuntime:
        def readiness(self):
            return {"ready": False, "reason": "isolation_missing"}

        def evaluator(self, *_):
            pytest.fail("Native candidate execution is not isolated")

    runtime = NativeRuntime()
    binding = FrozenEvaluationBinding(data_fingerprint="a" * 64,
                                      evaluation_contract_fingerprint="b" * 64,
                                      expected_counts=ExpectedCounts(samples=1, positive=1, negative=0,
                                                                    groups=1, target_instances=1),
                                      sample_ids=("synthetic-dev",), registration_ref="fixture://dev")
    pipeline = ExperimentPipeline(tmp_path / "pipeline", seed=SeedSnapshot(root=tmp_path / "seed",
                                  allowed_files=("src/algorithm.py",), expected_fingerprint="c" * 64),
                                  binding=binding, proposal_resolver=lambda _: None,
                                  builder=lambda *_: None, validator=lambda *_: None,
                                  evaluator=runtime.evaluator, execution_enabled=True)
    assert pipeline.readiness()["missing"] == ["evaluator"]
    assert not (tmp_path / "pipeline").exists()

