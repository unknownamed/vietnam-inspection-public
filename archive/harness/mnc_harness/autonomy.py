"""Explicit assembly of the opt-in autonomous development cycle.

Construction verifies registered source metadata and opens the controller ledger.
It never starts a loop, invokes AI, imports candidate code, or changes a runtime's
execution authorization. Readiness is a pure wiring check.
"""

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

from .candidate_runtime import CandidateCpuRuntime
from .candidates import SeedSnapshot, inspect_seed
from .coding import CodexCandidateBuilder
from .experiments import ExperimentPipeline, FrozenEvaluationBinding
from .model_port import ExecutionPolicy
from .planning import CodexPlanningProvider, PlanningScope
from .research import ResearchController
from .research_runtime import ResearchLoop


@dataclass(frozen=True)
class AutonomousDevelopment:
    """Connected handles; callers explicitly choose whether to run a cycle."""

    root: Path
    scope: PlanningScope
    seed: SeedSnapshot
    binding: FrozenEvaluationBinding
    execution_policy: ExecutionPolicy
    planner: CodexPlanningProvider
    builder: CodexCandidateBuilder
    pipeline: ExperimentPipeline
    candidate_runtime: CandidateCpuRuntime
    controller: ResearchController
    loop: ResearchLoop

    def readiness(self) -> dict:
        """No files, processes, images, model execution or transport requests.

        Nested provider ``readiness`` methods share this pure metadata contract.
        A connected native CPU worker alone does not prove candidate isolation.
        """
        enabled = self.execution_policy.research_enabled
        flags = (
            self.planner.execution_enabled, self.builder.execution_enabled,
            self.pipeline.execution_enabled, self.controller.execution_enabled,
            self.loop.execution_enabled, getattr(self.candidate_runtime, "execution_enabled", None),
        )
        consistent = all(type(value) is bool and value is enabled for value in flags)
        transport_matches = (
            getattr(self.planner.transport, "fingerprint", None) == self.scope.transport_fingerprint
            and self.builder.transport is self.planner.transport
        )
        pipeline = self.pipeline.readiness()
        ready = enabled and consistent and transport_matches and pipeline["ready"] is True
        reason = (
            "execution_policy_changed" if not consistent else
            "transport_scope_changed" if not transport_matches else
            "execution_paused" if not enabled else pipeline["reason"]
        )
        return {"ready": ready, "execution_enabled": enabled, "reason": reason,
                "training_required": self.pipeline.training_required,
                "pipeline": pipeline}


def create_autonomous_development(
    root: Path, *, scope: PlanningScope, seed: SeedSnapshot,
    binding: FrozenEvaluationBinding, transport, candidate_runtime: CandidateCpuRuntime,
    execution_policy: ExecutionPolicy | None = None, training_required: bool = True,
    resource_guard: Callable[[], bool] | None = None,
) -> AutonomousDevelopment:
    """Bind planning → source edits → validation → TRAIN → full DEV → next plan.

    ``research_enabled`` governs this development path. ``inference_enabled`` is
    the separate operator inspection path. Both default to false. A caller must
    supply an already authorized candidate runtime with the same research flag;
    this factory never enables that runtime or supplies an isolation provider.

    Seed verification reads only registered UTF-8 source metadata. Sources remain
    untouched, and every candidate starts from that registered seed. No automatic
    promotion of a previous winner or of DEV into a final test is performed.
    """
    policy = execution_policy if execution_policy is not None else ExecutionPolicy()
    if (not isinstance(policy, ExecutionPolicy)
            or any(type(value) is not bool for value in (
                policy.inference_enabled, policy.research_enabled, policy.lab_enabled))):
        raise ValueError("autonomy_execution_policy_invalid")
    if policy.lab_enabled:
        raise ValueError("lab_executor_not_connected")
    if (not isinstance(scope, PlanningScope) or not isinstance(seed, SeedSnapshot)
            or not isinstance(binding, FrozenEvaluationBinding)):
        raise ValueError("autonomy_registration_invalid")
    if (scope.data_fingerprint != binding.data_fingerprint
            or scope.evaluation_contract_fingerprint != binding.evaluation_contract_fingerprint):
        raise ValueError("autonomy_scope_binding_mismatch")
    if scope.implementation_fingerprint != seed.expected_fingerprint:
        raise ValueError("autonomy_scope_seed_mismatch")
    if getattr(transport, "fingerprint", None) != scope.transport_fingerprint:
        raise ValueError("autonomy_transport_scope_mismatch")
    runtime_enabled = getattr(candidate_runtime, "execution_enabled", None)
    if type(runtime_enabled) is not bool or runtime_enabled is not policy.research_enabled:
        raise ValueError("autonomy_execution_policy_mismatch")
    runtime_fingerprint = getattr(candidate_runtime, "fingerprint", None)
    if (binding.runtime_fingerprint is not None
            and binding.runtime_fingerprint != runtime_fingerprint):
        raise ValueError("autonomy_runtime_binding_mismatch")
    if runtime_fingerprint is not None:
        binding = replace(binding, runtime_fingerprint=runtime_fingerprint)
    if type(training_required) is not bool:
        raise ValueError("autonomy_training_flag_invalid")
    if resource_guard is not None and not callable(resource_guard):
        raise ValueError("autonomy_resource_guard_invalid")
    location = Path(root).absolute()
    # Runtime output must not be placed inside the registered source tree.
    source_root = seed.root.resolve()
    for path in (location, getattr(candidate_runtime, "runtime_root", None)):
        if path is not None and (Path(path).resolve().is_relative_to(source_root)
                                 or source_root.is_relative_to(Path(path).resolve())):
            raise ValueError("autonomy_seed_runtime_overlap")
    if inspect_seed(seed.root, seed.allowed_files) != seed.expected_fingerprint:
        raise ValueError("candidate_seed_changed")

    enabled = policy.research_enabled
    planner = CodexPlanningProvider(location / "planning", scope, transport, execution_enabled=enabled)
    builder = CodexCandidateBuilder(location / "coding", transport, execution_enabled=enabled)
    pipeline = ExperimentPipeline(
        location / "experiments", seed=seed, binding=binding,
        proposal_resolver=planner.resolve, builder=builder,
        validator=getattr(candidate_runtime, "validator", None),
        trainer=getattr(candidate_runtime, "trainer", None),
        evaluator=getattr(candidate_runtime, "evaluator", None),
        training_required=training_required, execution_enabled=enabled,
    )
    controller = ResearchController(location / "controller", execution_enabled=enabled,
                                    planner=planner, runner=pipeline)
    loop = ResearchLoop(controller, execution_enabled=enabled, resource_guard=resource_guard)
    return AutonomousDevelopment(
        root=location, scope=scope, seed=seed, binding=binding, execution_policy=policy,
        planner=planner, builder=builder, pipeline=pipeline, candidate_runtime=candidate_runtime,
        controller=controller, loop=loop,
    )
