"""Explicit helper-agent settings for development; never spawns an agent.

These settings concern coding assistants, not the DINO inspection model. A
caller must supply real available slots and persist observed turn_context before
claiming the requested model/effort was actually used. Side chats cannot launch.
"""
from dataclasses import asdict, dataclass
from pathlib import Path
import json
import tomllib


_TASKS = {
    "status": ("explorer", "low"),
    "file_lookup": ("explorer", "low"),
    # explorer is read-only; writing even simple documentation needs explicit
    # low settings rather than granting a read-only role write authority.
    "document_update": ("explicit_low_writer", "low"),
    "implementation": ("worker", "medium"),
    "ordinary_tests": ("worker", "medium"),
    "evaluation_contract": ("complex_review", "high"),
    "training_contract": ("complex_review", "high"),
    "resource_safety": ("complex_review", "high"),
    "data_leakage": ("complex_review", "high"),
    "nontrivial_debug": ("complex_review", "high"),
    "unresolved_conflicting_evidence": ("deep_analysis", "ultra"),
}
_FILES = {"complex_review": "complex-review", "deep_analysis": "deep-analysis"}


@dataclass(frozen=True)
class AgentSelection:
    task_kind: str
    profile: str
    model: str
    reasoning_effort: str
    justification: str | None = None

    def __post_init__(self):
        if (_TASKS.get(self.task_kind) != (self.profile, self.reasoning_effort)
                or self.model != "gpt-6.1-sol"):
            raise ValueError("helper_policy_mismatch")
        if self.reasoning_effort == "ultra" and (not isinstance(self.justification, str)
                                                   or len(self.justification.strip()) < 20):
            raise ValueError("ultra_requires_specific_unresolved_cause")

    def request(self, *, task_name: str, message: str, side_conversation: bool,
                available_slots: int, supported_profiles: tuple[str, ...]) -> dict:
        """Produce tool arguments, without calling a collaboration tool.

        A profile-capable tool uses its pinned role settings. Otherwise the
        request explicitly supplies model/effort. Both use minimal fresh context
        so full-history inheritance cannot silently override the selection.
        """
        if side_conversation is not False:
            raise ValueError("side_conversation_agent_creation_forbidden")
        if type(available_slots) is not int or available_slots < 1:
            raise ValueError("no_observed_agent_slot")
        if (not task_name or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_"
                                 for c in task_name) or not message.strip()):
            raise ValueError("bounded_agent_task_required")
        result = {"task_name": task_name, "message": message, "fork_turns": "none"}
        if self.profile in supported_profiles:
            result["agent_type"] = self.profile
        else:
            result.update(model=self.model, reasoning_effort=self.reasoning_effort)
        return result

    def confirm(self, turn_context: dict) -> dict:
        """Confirm actual settings, not a spawn request or an agent count.

        The caller extracts these two fields from real provider turn_context;
        missing observations stay pending and a mismatch blocks acceptance.
        """
        if type(turn_context) is not dict:
            raise ValueError("actual_turn_context_required")
        observed_model = turn_context.get("model")
        observed_effort = turn_context.get("reasoning_effort")
        state = ("pending_actual_turn_context" if observed_model is None or observed_effort is None
                 else "confirmed" if (observed_model, observed_effort) ==
                 (self.model, self.reasoning_effort) else "configuration_mismatch")
        return {"requested": asdict(self), "actual_model": observed_model,
                "actual_reasoning_effort": observed_effort, "state": state,
                "settings_verified": state == "confirmed", "inspection_model_changed": False}


def select_agent(task_kind: str, *, project: Path, justification: str | None = None) -> AgentSelection:
    """Read existing project profiles; no config rewriting or worker restart."""
    if task_kind not in _TASKS:
        raise ValueError("agent_task_kind_unregistered")
    profile, effort = _TASKS[task_kind]
    if effort == "ultra" and (not isinstance(justification, str) or len(justification.strip()) < 20):
        raise ValueError("ultra_requires_specific_unresolved_cause")
    folder = Path(project) / ".codex"
    base = tomllib.loads((folder / "config.toml").read_text(encoding="utf8"))["agents"]
    spec = ({"model": "gpt-6.1-sol", "model_reasoning_effort": "low"}
            if profile == "explicit_low_writer" else
            tomllib.loads((folder / "agents" / (_FILES.get(profile, profile) + ".toml"))
                          .read_text(encoding="utf8")))
    if (base.get("default_subagent_model") != "gpt-6.1-sol"
            or base.get("default_subagent_reasoning_effort") != "medium"
            or spec.get("model") != "gpt-6.1-sol"
            or spec.get("model_reasoning_effort") != effort):
        raise ValueError("project_agent_profile_settings_changed")
    return AgentSelection(task_kind, profile, spec["model"], effort, justification)


def persist_observation(path: Path, selection: AgentSelection, turn_context: dict) -> dict:
    """Append-only per-call evidence. Never invent missing actual settings."""
    result = selection.confirm(turn_context)
    with Path(path).open("x", encoding="utf8") as handle:
        json.dump(result, handle, ensure_ascii=False, allow_nan=False, indent=2)
    return result
