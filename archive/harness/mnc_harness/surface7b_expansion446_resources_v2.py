"""Separate the finite446 job from the main GPU3/CPU4-7 evaluation.

Only the exact GPU/CPU placement changes. Previously frozen v1/v2 sources,
scientific inputs, teacher reuse and all ownership/pressure limits are retained.
No process is launched here.
"""
from pathlib import Path
import ast
import json

from .reviewed_phase_handoff_v1 import pin
from .surface7b_expansion446_v1 import canonical
from .surface7b_expansion446_sources_v1 import OUT, once


def placement_source(source, kind):
    if kind == "guard":
        return once(source, '"CPUAffinity": "4 5 6 7"', '"CPUAffinity": "8 9 10 11"')
    if kind in ("worker", "parent"):
        count = source.count("[4,5,6,7]")
        if count != 2:
            raise ValueError("exact_original_CPU_binding_sites_changed")
        return source.replace("[4,5,6,7]", "[8,9,10,11]")
    raise ValueError("unknown_resource_binding_kind")


def bind_separate_resources(root, gpu_uuid):
    from uuid import UUID
    if not gpu_uuid.startswith("GPU-") or str(UUID(gpu_uuid[4:])) != gpu_uuid[4:]:
        raise ValueError("canonical_observed_GPU_required")
    root, out = Path(root).resolve(), Path(root).resolve() / OUT
    old = json.loads((out / "Root-source-freeze-v3.json").read_bytes())
    old_by_name = {Path(ref["path"]).name: ref for ref in old["source_pins"]}
    def checked(name):
        ref = old_by_name[name]
        path = Path(ref["path"])
        path = path if path.is_absolute() else root / path
        observed = pin(path)
        if any(observed[key] != ref[key] for key in ("sha256", "bytes")):
            raise ValueError("preserved446_source_changed")
        return path.read_text(encoding="utf8")
    def new(name, source):
        ast.parse(source)
        with (out / name).open("xb") as handle:
            handle.write(source.encode("utf8"))
        return pin(out / name)
    worker = new("lastnorm446-worker-v2.py", placement_source(checked("lastnorm446-worker-v1.py"), "worker"))
    guard_text = placement_source(checked("lastnorm446-guard-v1.py"), "guard")
    guard_text = guard_text.replace("lastnorm446-worker-v1.py", "lastnorm446-worker-v2.py")
    guard_text = once(guard_text, old_by_name["lastnorm446-worker-v1.py"]["sha256"], worker["sha256"])
    guard = new("lastnorm446-guard-v2.py", guard_text)
    parent_text = placement_source(checked("run-owned-lastnorm446-v2.py"), "parent")
    parent_text = parent_text.replace("lastnorm446-worker-v1.py", "lastnorm446-worker-v2.py")
    parent_text = parent_text.replace("lastnorm446-guard-v1.py", "lastnorm446-guard-v2.py")
    parent = new("run-owned-lastnorm446-v3.py", parent_text)
    replaced = {"lastnorm446-worker-v1.py", "lastnorm446-guard-v1.py", "run-owned-lastnorm446-v2.py"}
    refs = [ref for ref in old["source_pins"] if Path(ref["path"]).name not in replaced]
    refs += [{**ref, "path": str(Path(ref["path"]).relative_to(root)).replace("\\", "/")}
             for ref in (worker, guard, parent)]
    proof = {"state": "separate_GPU2_CPU8_11_sources_qualified_not_actual_ML",
        "CPU_affinity": [8,9,10,11], "GPU_uuid": gpu_uuid,
        "science_changed": False, "resource_limits_relaxed": False,
        "same_parent_known_GPU_postaudit_fix": "module.GPU_UUID=c['gpu_uuid']" in parent_text,
        "previous_freeze_preserved": pin(out / "Root-source-freeze-v3.json"),
        "source_pins": [worker, guard, parent], "new_optimizer_updates": 0}
    with (out / "source-qualification-v3.json").open("xb") as handle:
        handle.write(canonical(proof))
    freeze = {**old, "execution_gpu_uuid": gpu_uuid, "source_pins": refs,
        "execution_CPU_affinity": [8,9,10,11],
        "qualified_owned_parent": "run-owned-lastnorm446-v3.py",
        "placement_qualification": pin(out / "source-qualification-v3.json"),
        "scope": "independent446_GPU2_CPU8_11_new_binding_not_actual_launch"}
    target = out / "Root-source-freeze-v4.json"
    with target.open("xb") as handle:
        handle.write(canonical(freeze))
    return pin(target)
