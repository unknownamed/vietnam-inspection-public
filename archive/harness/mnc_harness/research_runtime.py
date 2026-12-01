"""Explicit local research wiring and a cooperative loop; never auto-started."""

from dataclasses import dataclass
from pathlib import Path
from threading import Event, Lock
from typing import Callable

from .model_port import ExecutionPolicy
from .research import ExecutionPaused, ExperimentRunner, ResearchController


class ResearchLoop:
    """Continue successful/diagnosed iterations without replaying chat history.

    Pauses and resource checks are honored between provider calls. Providers must
    separately contain and terminate their own in-flight subprocesses. No service,
    scheduler, thread or external provider is started by constructing this class.
    """

    def __init__(self, controller: ResearchController, *, execution_enabled: bool = False,
                 resource_guard: Callable[[], bool] | None = None):
        self.controller = controller
        self.execution_enabled = execution_enabled
        self.resource_guard = resource_guard or (lambda: True)
        self._lock = Lock()

    def run(self, *, max_cycles: int | None = None, stop: Event | None = None) -> dict:
        if not self.execution_enabled or not self.controller.execution_enabled:
            raise ExecutionPaused("Research execution is paused")
        if max_cycles is not None and (type(max_cycles) is not int or max_cycles < 1):
            raise ValueError("A positive optional cycle bound is required")
        if not self._lock.acquire(blocking=False):
            return {"cycles": 0, "reason": "loop_already_active", "status": self.controller.status()}
        cycles = 0
        reason = "cycle_bound_reached"
        try:
            while max_cycles is None or cycles < max_cycles:
                if stop is not None and stop.is_set():
                    self.controller.control("pause")
                    reason = "stop_requested"
                    break
                try:
                    available = self.resource_guard() is True
                except Exception:
                    available = False
                if not available:
                    self.controller.control("pause")
                    reason = "resource_unavailable"
                    break
                try:
                    status = self.controller.cycle()
                except ExecutionPaused:
                    reason = "execution_paused"
                    break
                cycles += 1
                if status["state"] != "idle":
                    reason = status["reason"]
                    break
            return {"cycles": cycles, "reason": reason, "status": self.controller.status()}
        finally:
            self._lock.release()


@dataclass(frozen=True)
class ResearchRuntime:
    controller: ResearchController
    loop: ResearchLoop


def create_research_runtime(root: Path, *, scope, transport,
                            experiment_runner: ExperimentRunner | None = None,
                            execution_policy: ExecutionPolicy | None = None,
                            resource_guard: Callable[[], bool] | None = None) -> ResearchRuntime:
    """Connect a planner and a separately authorized experiment implementation.

    There is no default experiment runner, generated shell execution or lab path.
    A missing runner is detected before any paid planning invocation. The scope
    must identify actual DEV data; exposed diagnostics cannot be relabeled here.
    """
    from .planning import CodexPlanningProvider

    policy = execution_policy or ExecutionPolicy()
    if policy.lab_enabled:
        raise ValueError("lab_executor_not_connected")
    if getattr(transport, "fingerprint", None) != scope.transport_fingerprint:
        raise ValueError("Planning transport differs from its trusted scope")
    location = Path(root)
    planner = CodexPlanningProvider(location / "planning", scope, transport,
                                    execution_enabled=policy.research_enabled)
    controller = ResearchController(location / "controller", execution_enabled=policy.research_enabled,
                                    planner=planner, runner=experiment_runner)
    return ResearchRuntime(controller, ResearchLoop(controller, execution_enabled=policy.research_enabled,
                                                     resource_guard=resource_guard))
